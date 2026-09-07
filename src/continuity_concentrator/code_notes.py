"""File-adjacent authored notes and explicit, revision-checked register copies.

Markdown is the editing source. Hash comparisons establish observed byte
freshness only; neither a template nor a successful sync certifies its meaning.
"""
from __future__ import annotations

import copy
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import uuid

import yaml

from .records import (
    ContinuityError, METADATA_FIELDS, RELATIONS, STATUSES, UUID_PATTERN,
    canonical_json, identity, normalize_record, utc_now,
)
from .sources import (
    _current_bytes, _decode, _relative_path, _signature, _source_error, _source_fd,
)


NOTE_SCHEMA = "continuity-code-note/v1"
RESULT_SCHEMA = "continuity-code-note-result/v1"
SECTIONS = ("役割", "構成", "入出力", "守る条件", "依存・関連", "変更時の確認", "未確認")
_HASH = re.compile(r"[0-9a-f]{64}\Z")


def _fail(code: str, message: str, **detail) -> None:
    raise ContinuityError(code, message, detail)


class _UniqueLoader(yaml.SafeLoader):
    """Reject duplicate keys at every mapping depth, including relation rows."""

    def construct_mapping(self, node, deep=False):
        result = {}
        for key_node, value_node in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in result:
                _fail("code_note_invalid", "Metadata keys must be unique strings.")
            result[key] = self.construct_object(value_node, deep=deep)
        return result


def _path(path) -> str:
    if not isinstance(path, str):
        _fail("invalid_argument", "path must be a string.")
    return _relative_path(path)


def _project(service, project_id) -> dict:
    if not isinstance(project_id, str):
        _fail("invalid_argument", "project_id must be a string.")
    return service.register.project(project_id)


def _hash(value, field: str) -> str:
    if not isinstance(value, str) or _HASH.fullmatch(value) is None:
        _fail("invalid_argument", "Expected a lowercase SHA256 digest.", field=field)
    return value


def _snapshot(root: Path, path: str) -> dict:
    # Unlike snapshot_source's caller convenience, do not resolve a changed root
    # again: descendant reads remain anchored by the no-follow directory opens.
    content = _current_bytes(root, path)
    return {"path": path, "sha256": hashlib.sha256(content).hexdigest(),
            "size_bytes": len(content), "observed_at": utc_now(), "text": _decode(content, path)}


def _sections(markdown: str) -> dict[str, str]:
    found: dict[str, list[str]] = {}
    active = None
    fence = None
    for line in markdown.splitlines(keepends=True):
        bare = line.rstrip("\r\n")
        opening = re.match(r"^ {0,3}(`{3,}|~{3,})(.*)$", bare)
        if fence is not None:
            if active is not None:
                found[active].append(line)
            if re.fullmatch(r" {0,3}" + re.escape(fence[0]) + "{" + str(fence[1]) + r",}[ \t]*", bare):
                fence = None
            continue
        if opening and (opening[1][0] == "~" or "`" not in opening[2]):
            fence = (opening[1][0], len(opening[1]))
            if active is not None:
                found[active].append(line)
            continue
        heading = re.match(r"^ {0,3}(#{1,6})(?:[ \t]+|$)(.*)$", bare)
        if heading and len(heading[1]) <= 2:
            title = re.sub(r"[ \t]+#+[ \t]*$", "", heading[2]).strip()
            active = title if len(heading[1]) == 2 and title in SECTIONS else None
            if active is not None:
                if active in found:
                    _fail("code_note_invalid", "Required sections must not be repeated.", section=active)
                found[active] = []
        elif active is not None:
            found[active].append(line)
    result = {name: "".join(lines).strip() for name, lines in found.items()}
    missing = [name for name in SECTIONS if not result.get(name)]
    if missing:
        _fail("code_note_invalid", "All seven required sections need content.", sections=missing)
    return {name: result[name] for name in SECTIONS}


def _parse(text: str, source_name: str) -> tuple[dict, str, dict]:
    lines = text.splitlines(keepends=True)
    if not lines or lines[0].strip() != "---":
        _fail("code_note_invalid", "A note must start with YAML front matter.")
    end = next((i for i in range(1, len(lines)) if lines[i].strip() == "---"), None)
    if end is None:
        _fail("code_note_invalid", "The front matter closing delimiter is missing.")
    try:
        metadata = yaml.load("".join(lines[1:end]), Loader=_UniqueLoader)
    except (yaml.YAMLError, RecursionError, TypeError) as error:
        raise ContinuityError("code_note_invalid", "Front matter must be a bounded YAML mapping.") from error
    required = {"schema_version", "entity_id", "source", "source_sha256", "status"}
    if not isinstance(metadata, dict) or not required <= metadata.keys() or metadata.keys() - required - {"relations"}:
        _fail("code_note_invalid", "Front matter fields do not match the note contract.")
    if metadata["schema_version"] != NOTE_SCHEMA:
        _fail("code_note_invalid", "Unsupported code-note schema.")
    entity_id = metadata["entity_id"]
    if not isinstance(entity_id, str) or not re.fullmatch(UUID_PATTERN, entity_id):
        _fail("code_note_invalid", "entity_id must contain a UUID only.")
    metadata["entity_id"] = str(uuid.UUID(entity_id))
    if not isinstance(metadata["source"], str) or metadata["source"] != source_name:
        _fail("code_note_invalid", "source must name the adjacent code basename.")
    if not isinstance(metadata["source_sha256"], str) or _HASH.fullmatch(metadata["source_sha256"]) is None:
        _fail("code_note_invalid", "source_sha256 must be a lowercase SHA256 digest.")
    if not isinstance(metadata["status"], str) or metadata["status"] not in STATUSES:
        _fail("code_note_invalid", "Unsupported note status.")
    relations = metadata.get("relations", [])
    if not isinstance(relations, list) or len(relations) > 200:
        _fail("code_note_invalid", "relations must be an array of at most 200 entries.")
    normalized = []
    for relation in relations:
        if not isinstance(relation, dict) or set(relation) != {"type", "ref", "revision"}:
            _fail("code_note_invalid", "Each relation needs explicit type, ref and revision.")
        if not isinstance(relation["type"], str) or relation["type"] not in RELATIONS:
            _fail("code_note_invalid", "Unsupported relation type.")
        revision = relation["revision"]
        if revision is not None and (type(revision) is not int or not 1 <= revision <= 9223372036854775807):
            _fail("code_note_invalid", "Relation revision must be null or a positive integer.")
        try:
            if not isinstance(relation["ref"], str) or len(relation["ref"]) > 16000:
                _fail("code_note_invalid", "Relation ref must be a bounded string.")
            ref = identity(relation["ref"])
        except ContinuityError as error:
            raise ContinuityError("code_note_invalid", "Relation ref must identify a UUID.") from error
        normalized.append({"type": relation["type"], "ref": ref, "revision": revision})
    metadata["relations"] = normalized
    markdown = "".join(lines[end + 1:])
    return metadata, markdown, _sections(markdown)


def _pair(service, project_id: str, path: str) -> dict:
    path = _path(path)
    project = _project(service, project_id)
    root = service._live_root(project)
    source = _snapshot(root, path)
    note_path = path + ".cc.md"
    note = _snapshot(root, note_path)
    metadata, markdown, sections = _parse(note["text"], PurePosixPath(path).name)
    return {"root": root, "path": path, "note_path": note_path, "source": source,
            "note": note, "metadata": metadata, "markdown": markdown, "sections": sections}


def _result(pair: dict) -> dict:
    return {"schema_version": RESULT_SCHEMA, "path": pair["path"], "note_path": pair["note_path"],
            "entity_id": pair["metadata"]["entity_id"], "note_sha256": pair["note"]["sha256"],
            "source_sha256": pair["source"]["sha256"]}


def _contracts(section: str) -> list[str]:
    bullets = []
    for line in section.splitlines():
        if not line.strip():
            continue
        bullet = re.match(r"^\s*(?:[-+*]|\d+[.)])[ \t]+(.+)$", line)
        if bullet:
            bullets.append(bullet[1])
        elif bullets and line[:1].isspace():
            bullets[-1] += "\n" + line.strip()
        else:
            return [section]
    return bullets or [section]


def _payload(pair: dict, project_id: str, previous: dict | None = None) -> dict:
    sections, metadata = pair["sections"], pair["metadata"]
    evidence = [copy.deepcopy(pair["source"]), copy.deepcopy(pair["note"])]
    if previous is not None:
        # Keep original observation timestamps for unchanged evidence so reads
        # and repeated syncs cannot manufacture new record revisions.
        for item in evidence:
            matches = [old for old in previous["evidence"] if old["path"] == item["path"] and old["sha256"] == item["sha256"]]
            if len(matches) == 1:
                item["observed_at"] = matches[0]["observed_at"]
    return {"schema_version": "continuity-record/v1", "entity_id": metadata["entity_id"], "project_id": project_id,
            "label": PurePosixPath(pair["path"]).name + " の理解", "kind": "note", "status": metadata["status"],
            "scope": pair["path"], "record_surface": {"context": sections["役割"], "current_state": sections["構成"],
                "action": sections["変更時の確認"], "detail_refs": [pair["path"], pair["note_path"]]},
            "body": pair["markdown"], "contracts": _contracts(sections["守る条件"]),
            "uncertainty": [{"kind": "unverified", "claim": sections["未確認"]}],
            "relations": metadata["relations"], "tags": ["code-note"],
            "origin": {"kind": "file", "path": pair["note_path"]}, "author": "code-note", "required": False, "evidence": evidence}


def _exists_without_links(root: Path, path: str) -> bool:
    """An old origin must actually be absent, not merely unreadable or a link."""
    parts = _relative_path(path).split("/")
    descriptors = []
    try:
        directory = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
        descriptors.append(directory)
        for index, part in enumerate(parts):
            try:
                entry = os.stat(part, dir_fd=directory, follow_symlinks=False)
            except FileNotFoundError:
                return False
            if stat.S_ISLNK(entry.st_mode):
                return True
            if index == len(parts) - 1:
                return True
            if not stat.S_ISDIR(entry.st_mode):
                return True
            directory = os.open(part, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW, dir_fd=directory)
            descriptors.append(directory)
    except OSError as error:
        raise _source_error(error, path) from error
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)
    return False


def _identity_check(latest: list[dict], project_id: str, pair: dict) -> dict | None:
    entity_id = pair["metadata"]["entity_id"]
    previous = next((r for r in latest if r["entity_id"] == entity_id), None)
    for record in latest:
        if record["project_id"] != project_id or record["entity_id"] == entity_id:
            continue
        if record.get("origin") == {"kind": "file", "path": pair["note_path"]}:
            _fail("code_note_conflict", "Another identity owns this note location.", entity_id=record["entity_id"])
        if record.get("author") == "code-note" and record.get("scope") == pair["path"]:
            _fail("code_note_conflict", "Another code-note identity owns this code location.", entity_id=record["entity_id"])
    if previous is None:
        return None
    if (previous["project_id"] != project_id or previous["kind"] != "note" or previous["author"] != "code-note"
            or "code-note" not in previous["tags"] or not previous.get("origin")
            or previous["origin"].get("kind") != "file"):
        _fail("code_note_conflict", "This UUID belongs to a record of another origin.", entity_id=entity_id)
    old_path = previous["origin"]["path"]
    if old_path != pair["note_path"] and _exists_without_links(pair["root"], old_path):
        _fail("code_note_conflict", "The previous note location still exists; the UUID is duplicated.",
              entity_id=entity_id, old_note_path=old_path)
    return previous


def _latest(connection) -> list[dict]:
    return [json.loads(row[0]) for row in connection.execute(
        "SELECT r.payload FROM records r WHERE r.revision="
        "(SELECT MAX(x.revision) FROM records x WHERE x.entity_id=r.entity_id)")]


def _assert_root(register, connection, project_id: str, root: Path) -> None:
    current = register._project(connection, project_id)
    if current["root"] != str(root):
        _fail("source_changed", "The project root changed after the file observations.", project_id=project_id)


def _assert_files_current(pair: dict) -> None:
    for name in ("source", "note"):
        try:
            current = _snapshot(pair["root"], pair[name]["path"])
        except ContinuityError as error:
            raise ContinuityError("source_changed", "A file became unavailable after its observation.",
                                  {"path": pair[name]["path"], "cause": error.code}) from error
        if current["sha256"] != pair[name]["sha256"]:
            _fail("source_changed", "A file changed during synchronization.", path=pair[name]["path"],
                  expected_sha256=pair[name]["sha256"], current_sha256=current["sha256"])


def init_note(service, project_id, path):
    """Exclusively publish an explicitly unfinished note beside a stable source."""
    path = _path(path)
    project = _project(service, project_id)
    root = service._live_root(project)
    source = _snapshot(root, path)
    entity_id = str(uuid.uuid4())
    metadata = {"schema_version": NOTE_SCHEMA, "entity_id": entity_id, "source": PurePosixPath(path).name,
                "source_sha256": source["sha256"], "status": "draft"}
    text = "---\n" + yaml.safe_dump(metadata, allow_unicode=True, sort_keys=False) + "---\n\n"
    text += "\n\n".join("## " + name + "\n\n未記述。コードと照合して記述する。" for name in SECTIONS) + "\n"
    content = text.encode("utf-8")
    note_path = path + ".cc.md"
    with _source_fd(root, path) as (source_fd, directory, name):
        before = os.fstat(source_fd)
        current = _snapshot(root, path)
        if current["sha256"] != source["sha256"] or _signature(before) != _signature(os.fstat(source_fd)):
            _fail("source_changed", "Code changed before note publication.", path=path)
        note_name = name + ".cc.md"
        try:
            os.stat(note_name, dir_fd=directory, follow_symlinks=False)
        except FileNotFoundError:
            pass
        else:
            _fail("code_note_exists", "The adjacent note already exists.", note_path=note_path)
        temporary_name = ".cc-note-" + uuid.uuid4().hex + ".tmp"
        descriptor = None
        try:
            descriptor = os.open(temporary_name, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW,
                                 0o600, dir_fd=directory)
            remaining = memoryview(content)
            while remaining:
                written = os.write(descriptor, remaining)
                if written <= 0:
                    raise OSError("Note write did not advance.")
                remaining = remaining[written:]
            os.fsync(descriptor)
            with service.register._connection() as connection:
                _assert_root(service.register, connection, project_id, root)
                with _source_fd(root, path) as (current_fd, current_directory, _):
                    if (_signature(os.fstat(current_fd)) != _signature(before)
                            or (os.fstat(current_directory).st_dev, os.fstat(current_directory).st_ino)
                            != (os.fstat(directory).st_dev, os.fstat(directory).st_ino)):
                        _fail("source_changed", "Code or its directory changed before publication.", path=path)
                try:
                    os.link(temporary_name, note_name, src_dir_fd=directory, dst_dir_fd=directory, follow_symlinks=False)
                except FileExistsError as error:
                    raise ContinuityError("code_note_exists", "The adjacent note already exists.", {"note_path": note_path}) from error
        finally:
            if descriptor is not None:
                os.close(descriptor)
                os.unlink(temporary_name, dir_fd=directory)
    return {"schema_version": RESULT_SCHEMA, "path": path, "note_path": note_path, "entity_id": entity_id,
            "source_sha256": source["sha256"], "note_sha256": hashlib.sha256(content).hexdigest(), "created": True}


def read_note(service, project_id, path):
    """Return complete authored text, observed freshness, and register equality."""
    pair = _pair(service, project_id, path)
    with service.register._connection() as connection:
        _assert_root(service.register, connection, project_id, pair["root"])
        previous = _identity_check(_latest(connection), project_id, pair)
    state = "absent"
    if previous is not None:
        proposed = _payload(pair, project_id, previous)
        # Only fields authored by this operation and the two evidence hashes
        # determine whether the saved copy is current. Never compare fresh
        # observation timestamps as if they were edits.
        state = "current" if all(previous.get(key) == value for key, value in proposed.items()) else "changed"
    result = _result(pair)
    result.update({"reviewed_source_sha256": pair["metadata"]["source_sha256"],
                   "source_state": "current" if pair["source"]["sha256"] == pair["metadata"]["source_sha256"] else "changed",
                   "status": pair["metadata"]["status"], "sections": pair["sections"], "markdown": pair["markdown"],
                   "relations": pair["metadata"]["relations"], "record_revision": previous["revision"] if previous else None,
                   "register_state": state})
    return result


def sync_note(service, project_id, path, expected_revision, expected_note_sha256, expected_source_sha256):
    """Copy checked file content in one identity/revision-guarded transaction."""
    if type(expected_revision) is not int or not 0 <= expected_revision <= 9223372036854775807:
        _fail("invalid_argument", "expected_revision must be zero or a positive SQLite-range integer.")
    _hash(expected_note_sha256, "expected_note_sha256")
    _hash(expected_source_sha256, "expected_source_sha256")
    pair = _pair(service, project_id, path)
    for name, expected in [("note", expected_note_sha256), ("source", expected_source_sha256)]:
        if pair[name]["sha256"] != expected:
            _fail("source_changed", "A file changed after the supplied hash observation.", path=pair[name]["path"],
                  expected_sha256=expected, current_sha256=pair[name]["sha256"])
    if pair["metadata"]["source_sha256"] != pair["source"]["sha256"]:
        _fail("code_note_stale", "The note has not been checked against the current code.", path=pair["path"])
    register = service.register
    with register._connection(write=True) as connection:
        _assert_root(register, connection, project_id, pair["root"])
        previous = _identity_check(_latest(connection), project_id, pair)
        current = previous["revision"] if previous else 0
        if expected_revision != current:
            _fail("revision_conflict", "Expected revision differs from committed state.",
                  expected_revision=expected_revision, current_revision=current, entity_id=pair["metadata"]["entity_id"])
        try:
            record = normalize_record(_payload(pair, project_id, previous), project_id)
        except ContinuityError as error:
            if error.code == "record_invalid":
                raise ContinuityError("code_note_invalid", "The authored note exceeds the existing record contract.",
                                      {"cause": error.message, "detail": error.detail}) from error
            raise
        _assert_files_current(pair)
        old_core = {key: value for key, value in previous.items() if key not in METADATA_FIELDS} if previous else None
        if old_core is not None and canonical_json(old_core) == canonical_json(record):
            saved = previous
        else:
            now = utc_now()
            if previous is not None:
                # Existing register timestamps are timezone-aware ISO8601. Use
                # parsed values to preserve its monotonic update-time rule.
                from datetime import datetime
                if datetime.fromisoformat(now) < datetime.fromisoformat(previous["updated_at"]):
                    now = previous["updated_at"]
            saved = dict(record, revision=current + 1, created_at=previous["created_at"] if previous else now, updated_at=now)
            register._insert_record(connection, saved)
    result = _result(pair)
    result.pop("entity_id")
    result["record"] = service._surface(saved)
    return result
