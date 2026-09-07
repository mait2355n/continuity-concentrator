"""Effect-free normalization for authored continuity records.

Validation establishes the declared record shape and evidence byte identity. It
does not establish the truth of a claim or a human acceptance decision.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any


class ContinuityError(ValueError):
    def __init__(self, code: str, message: str, detail: Any = None, hint: str | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = {} if detail is None else detail
        self.hint = hint or "Check the operation inputs and retry explicitly."


def canonical_json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def json_bytes(value: Any) -> int:
    return len(canonical_json(value).encode("utf-8"))


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


UUID_PATTERN = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
PROJECT_PATTERN = r"[A-Za-z0-9][A-Za-z0-9._-]{0,79}"
KINDS = {"source", "specification", "decision", "evidence", "task", "debt", "note"}
STATUSES = {"draft", "inferred", "confirmed", "open", "resolved", "superseded"}
RELATIONS = {"depends_on", "conflicts_with", "supersedes", "derived_from", "candidate_ref"}
UNCERTAINTIES = {"missing", "inferred", "conflicting", "unverified"}
METADATA_FIELDS = {"revision", "created_at", "updated_at"}
CORE_FIELDS = {
    "schema_version", "entity_id", "project_id", "label", "kind", "status", "scope",
    "record_surface", "body", "contracts", "uncertainty", "tags", "required",
    "evidence", "relations", "origin", "author",
}


def _fail(field: str, message: str) -> None:
    raise ContinuityError("record_invalid", message, {"field": field})


def _object(value: Any, field: str, allowed: set[str], required: set[str] | None = None) -> dict:
    if not isinstance(value, dict):
        _fail(field, "Expected an object.")
    if any(not isinstance(key, str) for key in value):
        _fail(field, "Object keys must be strings.")
    unknown = set(value) - allowed
    missing = (required or set()) - set(value)
    if unknown or missing:
        raise ContinuityError("record_invalid", "Object fields do not match the contract.",
                              {"field": field, "unknown": sorted(unknown), "missing": sorted(missing)})
    return value


def _text(value: Any, field: str, *, maximum: int = 16000, empty: bool = False) -> str:
    if not isinstance(value, str) or (not empty and not value.strip()) or len(value) > maximum:
        _fail(field, "Expected a bounded text string" + ("." if empty else " with nonempty content."))
    try:
        value.encode("utf-8")
    except UnicodeEncodeError:
        _fail(field, "Text must encode as UTF-8 without unpaired surrogates.")
    return value


def _array(value: Any, field: str, maximum: int = 200) -> list:
    if not isinstance(value, list) or len(value) > maximum:
        _fail(field, "Expected a bounded array.")
    return value


def _strings(value: Any, field: str, *, empty: bool = False) -> list[str]:
    return [_text(item, f"{field}[{i}]", empty=empty) for i, item in enumerate(_array(value, field))]


def _timestamp(value: Any, field: str) -> str:
    _text(value, field, maximum=100)
    try:
        parsed = datetime.fromisoformat(value[:-1] + "+00:00" if value.endswith("Z") else value)
        if parsed.tzinfo is None or parsed.utcoffset() is None:
            raise ValueError("timezone required")
    except ValueError:
        _fail(field, "Timestamp must be ISO 8601 with a timezone offset.")
    return value


def _revision(value: Any, field: str = "revision") -> int:
    if type(value) is not int or not 1 <= value <= 9223372036854775807:
        _fail(field, "Revision must be a positive SQLite-range integer, not a boolean.")
    return value


def _project_id(value: Any) -> str:
    if not isinstance(value, str) or not re.fullmatch(PROJECT_PATTERN, value):
        raise ContinuityError("project_id_invalid", "Project id must be a bounded slug.", {"project_id": value})
    return value


def identity(ref: Any) -> str:
    if not isinstance(ref, str):
        raise ContinuityError("reference_invalid", "Reference must be a UUID or label・UUID.")
    candidate = ref
    if "・" in ref:
        label, candidate = ref.rsplit("・", 1)
        if not label.strip():
            raise ContinuityError("reference_invalid", "Compact reference needs a nonempty label.")
    if not re.fullmatch(UUID_PATTERN, candidate):
        raise ContinuityError("reference_invalid", "Label alone is not an identity; supply UUID or label・UUID.",
                              {"ref": ref})
    return str(uuid.UUID(candidate))


def _path(value: Any, field: str) -> str:
    _text(value, field, maximum=16000)
    if (value.startswith("/") or "\\" in value or "\x00" in value
            or any(part in {"", ".", ".."} for part in value.split("/"))):
        _fail(field, "Source path must be canonical project-relative POSIX text without traversal.")
    return value


def _snapshot(value: Any, field: str) -> dict:
    keys = {"path", "sha256", "size_bytes", "observed_at", "text"}
    source = _object(value, field, keys, keys)
    path = _path(source["path"], field + ".path")
    text = _text(source["text"], field + ".text", maximum=1048576, empty=True)
    raw = text.encode("utf-8")
    if len(raw) > 1048576:
        _fail(field + ".text", "Source snapshot exceeds 1 MiB of UTF-8 bytes.")
    size = source["size_bytes"]
    if type(size) is not int or size < 0 or size != len(raw):
        _fail(field + ".size_bytes", "Snapshot size must equal its original UTF-8 byte length.")
    digest = source["sha256"]
    if (not isinstance(digest, str) or not re.fullmatch(r"[0-9a-f]{64}", digest)
            or digest != hashlib.sha256(raw).hexdigest()):
        _fail(field + ".sha256", "Snapshot SHA-256 does not match its text bytes.")
    return {"path": path, "sha256": digest, "size_bytes": size,
            "observed_at": _timestamp(source["observed_at"], field + ".observed_at"), "text": text}


def normalize_record(payload: Any, project_id: str) -> dict:
    """Normalize input and discard caller-owned copies of register metadata."""
    _project_id(project_id)
    source = _object(payload, "record", CORE_FIELDS | METADATA_FIELDS,
                     {"label", "kind", "record_surface"})
    if source.get("schema_version", "continuity-record/v1") != "continuity-record/v1":
        _fail("schema_version", "Only continuity-record/v1 is accepted.")
    if "project_id" in source and source["project_id"] != project_id:
        _fail("project_id", "Record project differs from the explicit operation project.")
    for field in METADATA_FIELDS & source.keys():
        if field == "revision":
            _revision(source[field])
        else:
            _timestamp(source[field], field)
    entity_id = identity(source["entity_id"]) if "entity_id" in source else str(uuid.uuid4())
    # Compact notation belongs in references, not the canonical identity field.
    if "entity_id" in source and "・" in source["entity_id"]:
        _fail("entity_id", "entity_id must contain UUID only.")
    kind = source["kind"]
    status = source.get("status", "draft")
    if not isinstance(kind, str) or kind not in KINDS:
        _fail("kind", "Unsupported record kind.")
    if not isinstance(status, str) or status not in STATUSES:
        _fail("status", "Unsupported declared record status.")
    surface_keys = {"context", "current_state", "action", "detail_refs"}
    surface = _object(source["record_surface"], "record_surface", surface_keys, surface_keys)
    record_surface = {field: _text(surface[field], "record_surface." + field)
                      for field in ("context", "current_state", "action")}
    record_surface["detail_refs"] = _strings(surface["detail_refs"], "record_surface.detail_refs")
    body = _text(source.get("body", ""), "body", maximum=1048576, empty=True)
    if len(body.encode("utf-8")) > 1048576:
        _fail("body", "Body exceeds 1 MiB of UTF-8 bytes.")
    required = source.get("required", False)
    if type(required) is not bool:
        _fail("required", "required must be a boolean.")
    uncertainty = []
    for i, item in enumerate(_array(source.get("uncertainty", []), "uncertainty")):
        field = f"uncertainty[{i}]"
        _object(item, field, {"kind", "claim"}, {"kind", "claim"})
        if not isinstance(item["kind"], str) or item["kind"] not in UNCERTAINTIES:
            _fail(field + ".kind", "Unsupported uncertainty kind.")
        uncertainty.append({"kind": item["kind"], "claim": _text(item["claim"], field + ".claim")})
    relations = []
    for i, item in enumerate(_array(source.get("relations", []), "relations")):
        field = f"relations[{i}]"
        _object(item, field, {"type", "ref", "revision"}, {"type", "ref"})
        if not isinstance(item["type"], str) or item["type"] not in RELATIONS:
            _fail(field + ".type", "Unsupported relation type.")
        _text(item["ref"], field + ".ref")
        observed_revision = item.get("revision")
        if observed_revision is not None:
            _revision(observed_revision, field + ".revision")
        relations.append({"type": item["type"], "ref": identity(item["ref"]), "revision": observed_revision})
    origin = source.get("origin")
    if origin is not None:
        _object(origin, "origin", {"kind", "path"}, {"kind", "path"})
        if origin["kind"] != "file":
            _fail("origin.kind", "Only explicit file origins are accepted.")
        origin = {"kind": "file", "path": _path(origin["path"], "origin.path")}
    return {
        "schema_version": "continuity-record/v1", "entity_id": entity_id, "project_id": project_id,
        "label": _text(source["label"], "label", maximum=500), "kind": kind, "status": status,
        "scope": _text(source.get("scope", ""), "scope", maximum=500, empty=True),
        "record_surface": record_surface, "body": body,
        "contracts": _strings(source.get("contracts", []), "contracts"),
        "uncertainty": uncertainty, "tags": _strings(source.get("tags", []), "tags", empty=True),
        "required": required,
        "evidence": [_snapshot(item, f"evidence[{i}]") for i, item in
                     enumerate(_array(source.get("evidence", []), "evidence", 100))],
        "relations": relations, "origin": origin,
        "author": _text(source.get("author", "unspecified"), "author"),
    }
