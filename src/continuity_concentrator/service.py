"""Operational continuity lifecycle over an explicitly selected local register.

Source text is inert evidence. Selection is lexical and relation-driven; this
module neither infers human acceptance nor executes instructions in records.
"""
from __future__ import annotations

import copy
import hashlib
import inspect
import re
from pathlib import Path
from typing import Any

from .dependents import registered_uses
from .records import CORE_FIELDS, ContinuityError, canonical_json, identity, json_bytes, utc_now
from .register import Register
from .sources import check_evidence, discover_sources, read_excerpt, snapshot_source


RESULT_VERSION = "continuity-result/v1"
DEFAULT_BUDGET = 32768
MAX_BUDGET = 4 * 1024 * 1024
KINDS = {"source", "specification", "decision", "evidence", "task", "debt", "note"}


def envelope(operation: str, data: Any = None, error: Any = None) -> dict:
    return {"schema_version": RESULT_VERSION, "ok": error is None,
            "operation": operation, "data": data, "error": error}


def fail(code: str, message: str, **detail: Any) -> None:
    raise ContinuityError(code, message, detail=detail)


def integer(value: Any, name: str, minimum: int, maximum: int) -> int:
    if type(value) is not int or not minimum <= value <= maximum:
        fail("invalid_argument", f"{name} must be an integer in {minimum}..{maximum}.")
    return value


def strings(value: Any, name: str, maximum: int = 200) -> list[str]:
    if not isinstance(value, list) or len(value) > maximum or any(
        not isinstance(v, str) or not v.strip() or len(v) > 16000 for v in value
    ):
        fail("invalid_argument", f"{name} must be a bounded array of nonempty strings.")
    return value


def _read_ref(ref: str) -> str:
    """A display label may itself be a handle. Normalize only v1 query inputs."""
    if isinstance(ref, str) and ref.startswith("@") and "・" in ref:
        try:
            return identity(ref)
        except ContinuityError as exc:
            if exc.code != "reference_invalid":
                raise
            # Preserve the existing error or missing entry for malformed inputs.
    return ref


def scope_matches(record_scope: str, requested: str) -> bool:
    return not requested or not record_scope or record_scope == requested or requested.startswith(record_scope + "/") or record_scope.startswith(requested + "/")


def evidence_metadata(record: dict) -> list[dict]:
    return [{k: v for k, v in e.items() if k != "text"} for e in record["evidence"]]


def _terms(query: str) -> list[str]:
    parts = re.findall(r"[\w]+", query.casefold())
    terms: set[str] = set(parts)
    for part in parts:
        if any("\u3000" <= ch <= "\uffff" for ch in part):
            terms.update(part[i:i + 2] for i in range(len(part) - 1))
    return sorted(terms)


def _score(record: dict, query: str) -> tuple[int, list[str]]:
    if not query.strip():
        return 1, ["project_scope"]
    surface = record["record_surface"]
    fields = [(record["label"], 8), (" ".join(record["tags"]), 6),
              (" ".join(surface[k] for k in ("context", "current_state", "action")), 4),
              (" ".join(record["contracts"]), 4), (record["body"], 1)]
    found: set[str] = set()
    score = 0
    for term in _terms(query):
        for text, weight in fields:
            if term in text.casefold():
                score += weight
                found.add(term)
    return score, ["lexical:" + t for t in sorted(found)]


class ContinuityService:
    def __init__(self, store: Path | str):
        self.register = Register(Path(store))

    def init(self) -> dict:
        return self.register.initialize()

    @staticmethod
    def _live_root(project: dict) -> Path:
        root = Path(project["root"])
        try:
            if root.resolve(strict=True) != root or not root.is_dir():
                raise ValueError("The registered root is missing or redirects to another location.")
        except (OSError, ValueError, RuntimeError) as exc:
            raise ContinuityError("source_root_invalid", "The registered source root is unavailable or redirected; relocate explicitly.") from exc
        return root

    @classmethod
    def _evidence_checks(cls, project: dict, evidence: list[dict]) -> list[dict]:
        if not evidence:
            return []
        try:
            return check_evidence(cls._live_root(project), evidence)
        except ContinuityError as exc:
            if exc.code != "source_root_invalid":
                raise
            return [{"path": e["path"], "status": "unreadable", "expected_sha256": e["sha256"],
                     "current_sha256": None, "checked_at": utc_now(), "reason": exc.code} for e in evidence]

    def project_add(self, project_id: str, root: str, label: str | None = None) -> dict:
        return self.register.add_project(project_id, Path(root), label=label)

    def projects(self) -> dict:
        return {"projects": self.register.projects()}

    def code_note_init(self, project_id: str, path: str) -> dict:
        """Create an adjacent Markdown draft without changing code or records."""
        from .code_notes import init_note
        return init_note(self, project_id, path)

    def code_note_read(self, project_id: str, path: str, max_bytes: int = DEFAULT_BUDGET) -> dict:
        """Read the file-local explanation and expose source/register freshness."""
        from .code_notes import read_note
        return read_note(self, project_id, path)

    def code_note_sync(self, project_id: str, path: str, expected_revision: int,
                       expected_note_sha256: str, expected_source_sha256: str) -> dict:
        """Copy an explicitly observed file-local explanation into versioned storage."""
        from .code_notes import sync_note
        return sync_note(self, project_id, path, expected_revision,
                         expected_note_sha256, expected_source_sha256)

    def note(self, project_id: str, text: str, author: str = "unspecified",
             label: str = "メモ", scope: str = "") -> dict:
        """Save the supplied text verbatim. A note has no implied next action."""
        if not isinstance(text, str) or not text.strip():
            fail("invalid_argument", "text must contain non-whitespace characters.")
        record = {
            "kind": "note", "status": "draft", "author": author, "label": label,
            "scope": scope, "body": text,
            "record_surface": {
                "context": "作成時の原文（冒頭240字まで）",
                "current_state": text[:240] if text[:240].strip() else "（本文を参照）",
                "action": "指定なし", "detail_refs": [],
            },
        }
        return {"record": self._surface(self.register.put(record, project_id=project_id))}

    def capture(self, project_id: str, record: dict | list[dict],
                expected_revision: int | None = None, expected_revisions: dict | None = None,
                refresh_evidence: bool = False, refresh_relations: bool = False) -> dict:
        if type(refresh_evidence) is not bool or type(refresh_relations) is not bool:
            fail("invalid_argument", "refresh_evidence and refresh_relations must be boolean.")
        project = self.register.project(project_id)
        payloads = record if isinstance(record, list) else [record]
        if not payloads or len(payloads) > 1000 or any(not isinstance(r, dict) for r in payloads):
            fail("invalid_argument", "record must be an object or nonempty array of at most 1000 objects.")
        if expected_revision is not None:
            integer(expected_revision, "expected_revision", 1, 2147483647)
            if len(payloads) != 1 or expected_revisions is not None or not payloads[0].get("entity_id"):
                fail("invalid_argument", "expected_revision requires one identified record.")
            expected_revisions = {identity(payloads[0]["entity_id"]): expected_revision}
        prepared = []
        for raw in payloads:
            item = copy.deepcopy(raw)
            evidence = item.get("evidence", [])
            if not isinstance(evidence, list) or len(evidence) > 100:
                fail("invalid_argument", "evidence must be an array of at most 100 snapshots.")
            snapshots = []
            for entry in evidence:
                if not isinstance(entry, dict) or not isinstance(entry.get("path"), str):
                    fail("invalid_argument", "evidence entries require path.")
                if refresh_evidence or set(entry) == {"path"}:
                    entry = snapshot_source(self._live_root(project), entry["path"])
                snapshots.append(entry)
            item["evidence"] = snapshots
            relations = item.get("relations", [])
            if not isinstance(relations, list):
                fail("invalid_argument", "relations must be an array.")
            for relation in relations:
                if not isinstance(relation, dict):
                    fail("invalid_argument", "relations must contain objects.")
                if "revision" not in relation or refresh_relations:
                    try:
                        target = self.register.get(relation.get("ref"), project_id=project_id)
                        relation["revision"] = target["revision"]
                    except ContinuityError as exc:
                        if exc.code not in {"record_not_found", "record_project_conflict"}:
                            raise
                        relation["revision"] = None
            prepared.append(item)
        stored = self.register.put_many(prepared, project_id=project_id,
                                        expected_revisions=expected_revisions)
        return {"records": [self._surface(r) for r in stored]}

    def update(self, project_id: str, ref: str, expected_revision: int, patch: dict,
               refresh_evidence: bool = False, expected_source_hashes: dict | None = None) -> dict:
        """Replace authored fields sparsely, retaining omitted data and identity.

        Source expectations bind a refresh to bytes the caller observed. They
        do not certify the meaning of the patch or create a cross-file snapshot.
        """
        integer(expected_revision, "expected_revision", 1, 2147483647)
        if type(refresh_evidence) is not bool:
            fail("invalid_argument", "refresh_evidence must be boolean.")
        allowed = CORE_FIELDS - {"schema_version", "entity_id", "project_id"}
        if not isinstance(patch, dict) or set(patch) - allowed:
            fail("invalid_argument", "patch accepts authored fields only; identity and metadata cannot be patched.")
        project = self.register.project(project_id)
        previous = self.register.get(ref, project_id=project_id)
        if previous["revision"] != expected_revision:
            fail("revision_conflict", "The record changed; inspect its latest revision before retrying.",
                 expected_revision=expected_revision, current_revision=previous["revision"])
        item = copy.deepcopy(previous)
        item.update(copy.deepcopy(patch))
        if "record_surface" in patch:
            if not isinstance(patch["record_surface"], dict):
                fail("invalid_argument", "record_surface patch must be an object.")
            item["record_surface"] = {**previous["record_surface"], **copy.deepcopy(patch["record_surface"])}
        evidence = item["evidence"]
        if not isinstance(evidence, list) or len(evidence) > 100 or any(
            not isinstance(e, dict) or not isinstance(e.get("path"), str) for e in evidence
        ):
            fail("invalid_argument", "evidence must contain at most 100 objects with paths.")
        before_commit = None
        if refresh_evidence:
            paths = {e["path"] for e in evidence}
            if (not isinstance(expected_source_hashes, dict) or set(expected_source_hashes) != paths
                    or any(not isinstance(h, str) or re.fullmatch(r"[0-9a-f]{64}", h) is None
                           for h in expected_source_hashes.values())):
                fail("invalid_argument", "Refreshing requires an observed SHA256 for exactly every post-patch evidence path.")
            source_hashes = dict(expected_source_hashes)
            observed_root = project["root"]
            snapshots = {}
            for path in sorted(paths):
                snapshot = snapshot_source(self._live_root(project), path)
                if snapshot["sha256"] != source_hashes[path]:
                    fail("source_changed", "Source changed since observation; inspect its new difference before refreshing.",
                         path=path, expected_sha256=source_hashes[path], current_sha256=snapshot["sha256"])
                snapshots[path] = snapshot
            old = {}
            for entry in previous["evidence"]:
                old.setdefault((entry["path"], entry["sha256"]), entry)
            refreshed = []
            for entry in evidence:
                snapshot = snapshots[entry["path"]]
                # Equal bytes may have multiple saved observations. Preserve
                # each retained entry, including its own observation time.
                if entry in previous["evidence"] and entry["sha256"] == snapshot["sha256"]:
                    refreshed.append(copy.deepcopy(entry))
                else:
                    refreshed.append(copy.deepcopy(old.get((entry["path"], snapshot["sha256"]), snapshot)))
            item["evidence"] = refreshed

            def before_commit(connection):
                current_project = self.register._project(connection, project_id)
                if current_project["root"] != observed_root:
                    fail("source_changed", "The project root changed after the source observations.",
                         project_id=project_id, expected_root=observed_root, current_root=current_project["root"])
                for path, expected in sorted(source_hashes.items()):
                    try:
                        current = snapshot_source(self._live_root(current_project), path)
                    except ContinuityError as error:
                        raise ContinuityError("source_changed", "A source became unavailable after its observation.",
                                              {"path": path, "cause": error.code}) from error
                    if current["sha256"] != expected:
                        fail("source_changed", "Source changed before the reviewed update could commit.",
                             path=path, expected_sha256=expected, current_sha256=current["sha256"])
        elif expected_source_hashes is not None:
            fail("invalid_argument", "expected_source_hashes requires refresh_evidence=true.")
        if "relations" in patch and (not isinstance(patch["relations"], list) or any(
                not isinstance(r, dict) or "revision" not in r for r in patch["relations"])):
            fail("invalid_argument", "Patched relations require an explicit observed revision or null for unresolved.")
        # Register normalization rejects incomplete snapshots. Unlike capture,
        # update never silently snapshots sources or pins relation revisions.
        stored = self.register.put(item, project_id=project_id, expected_revision=expected_revision,
                                   _before_commit=before_commit)
        return {"record": self._surface(stored)}

    def source_changes(self, project_id: str, refs: list[str], paths: list[str] | None = None,
                       context_lines: int = 3, max_bytes: int = DEFAULT_BUDGET) -> dict:
        """Compare only explicitly selected evidence, without refreshing it."""
        from .source_changes import compare_sources
        strings(refs, "refs")
        if not refs:
            fail("invalid_argument", "At least one explicit record reference is required.")
        if paths is not None:
            strings(paths, "paths")
        integer(context_lines, "context_lines", 0, 10)
        project, index, handles = self._index(project_id)
        selected, missing = {}, []
        for ref in refs:
            try:
                rid = self._resolve_id(ref, index, handles)
                selected[rid] = index[rid]
            except ContinuityError as exc:
                if exc.code != "reference_not_found":
                    raise
                missing.append(ref)
        result = compare_sources(self._live_root(project), list(selected.values()),
                                 paths=paths, context_lines=context_lines)
        return {"schema_version": "continuity-source-changes/v1", **result, "missing": missing,
                "truth_boundary": "Byte differences of explicitly selected registered evidence only; "
                "not semantic impact, dependency completeness, or approval to refresh a claim. "
                "Sources are observed separately, not as an atomic filesystem snapshot."}

    def ingest(self, project_id: str, patterns: list[str], exclude: list[str] | None = None,
               max_files: int = 1000, max_file_bytes: int = 1048576,
               dry_run: bool = False) -> dict:
        strings(patterns, "patterns")
        if not patterns:
            fail("invalid_argument", "At least one explicit source pattern is required.")
        if exclude is not None:
            strings(exclude, "exclude")
        integer(max_files, "max_files", 1, 1000)
        integer(max_file_bytes, "max_file_bytes", 1, 1048576)
        if type(dry_run) is not bool:
            fail("invalid_argument", "dry_run must be boolean.")
        root = self._live_root(self.register.project(project_id))
        discovery = discover_sources(root, patterns, exclude=exclude, max_files=max_files)
        existing = {}
        for record in self.register.list_records(project_id):
            if record.get("origin") and record["kind"] == "source":
                locator = record["origin"]["path"]
                if locator in existing:
                    fail("ambiguous_source", "Multiple source records use the same locator.", path=locator)
                existing[locator] = record
        prepared, expected, unchanged = [], {}, []
        for path in discovery["paths"]:
            source = snapshot_source(root, path, max_bytes=max_file_bytes)
            previous = existing.get(path)
            prior_source = self._origin_evidence(previous) if previous else None
            if prior_source and source["sha256"] == prior_source["sha256"]:
                unchanged.append(previous["entity_id"])
                continue
            excerpt = source["text"][:1200].strip() or "(empty source file)"
            item = {
                "label": path if len(path) <= 500 else "…" + path[-499:], "kind": "source", "status": "draft", "scope": "",
                "record_surface": {
                    "context": f"Literal source snapshot: {path}",
                    "current_state": excerpt,
                    "action": "Extract and verify task-relevant specifications or decisions before relying on this draft source excerpt.",
                    "detail_refs": [path],
                },
                "body": source["text"], "evidence": [source], "tags": ["source-import"],
                "origin": {"kind": "file", "path": path}, "author": "source-adapter",
                "uncertainty": [{"kind": "unverified", "claim": "The excerpt is literal source content, not a verified semantic summary."}],
            }
            if previous:
                prior_excerpt = prior_source["text"][:1200].strip() or "(empty source file)"
                expected_surface = {**item["record_surface"], "current_state": prior_excerpt}
                if previous["body"] != prior_source["text"] or previous["record_surface"] != expected_surface:
                    fail("source_customized", "This source has an authored body or recovery surface; update it explicitly with capture and expected_revision.", ref=previous["entity_id"], path=path)
                # Ingest owns the literal source projection only. User-added
                # scope, contracts, relations and uncertainty survive refresh.
                old = copy.deepcopy(previous)
                old.update({k: item[k] for k in ("body", "record_surface", "status")})
                old["evidence"] = [source if e["path"] == path else e for e in old["evidence"]]
                old["uncertainty"] = old["uncertainty"] + [u for u in item["uncertainty"] if u not in old["uncertainty"]]
                item = old
                expected[previous["entity_id"]] = previous["revision"]
            prepared.append(item)
        if dry_run:
            return {"dry_run": True, "paths": discovery["paths"], "excluded": discovery["excluded"],
                    "would_write": len(prepared), "unchanged": unchanged}
        written = self.register.put_many(prepared, project_id=project_id, expected_revisions=expected) if prepared else []
        return {"dry_run": False, "records": [self._surface(r) for r in written],
                "unchanged": unchanged, "excluded": discovery["excluded"],
                "source_count": len(discovery["paths"])}

    def _surface(self, record: dict) -> dict:
        return {"entity_id": record["entity_id"], "handle": self.register.handle(record["entity_id"]),
                "label": record["label"], "kind": record["kind"], "status": record["status"],
                "revision": record["revision"], "scope": record["scope"],
                "record_surface": copy.deepcopy(record["record_surface"])}

    @staticmethod
    def _origin_evidence(record: dict) -> dict:
        locator = record["origin"]["path"]
        matches = [e for e in record["evidence"] if e["path"] == locator]
        if len(matches) != 1:
            fail("source_evidence_ambiguous", "A source origin requires exactly one matching snapshot before automatic ingest or relocation.", ref=record["entity_id"], path=locator, matches=len(matches))
        return matches[0]

    def search(self, project_id: str, query: str = "", scope: str = "", kinds: list[str] | None = None,
               limit: int = 20, max_bytes: int = DEFAULT_BUDGET, view: str = "surface") -> dict:
        integer(limit, "limit", 1, 1000)
        if view not in ("surface", "index"):
            fail("invalid_argument", "view must be surface or index.")
        self._query_args(query, scope, kinds)
        records = self.register.list_records(project_id)
        results = []
        for record in records:
            if not scope_matches(record["scope"], scope) or (kinds and record["kind"] not in kinds):
                continue
            score, reason = _score(record, query)
            if score:
                item = self._surface(record)
                if view == "index":
                    item["context"] = item.pop("record_surface")["context"]
                item.update({"score": score, "selection_reason": reason})
                results.append(item)
        results.sort(key=lambda r: (-r["score"], r["entity_id"]))
        return {"results": results[:limit], "matched": len(results), "omitted_count": max(0, len(results) - limit),
                "selection_method": "deterministic lexical matching; not semantic completeness"}

    @staticmethod
    def _query_args(query: str, scope: str, kinds: list[str] | None) -> None:
        if not isinstance(query, str) or len(query) > 16000 or not isinstance(scope, str) or len(scope) > 500:
            fail("invalid_argument", "query and scope must be bounded strings.")
        if kinds is not None:
            strings(kinds, "kinds")
            if set(kinds) - KINDS:
                fail("invalid_argument", "Unknown record kind.", kinds=kinds)

    def _index(self, project_id: str) -> tuple[dict, dict, dict]:
        project = self.register.project(project_id)
        records = self.register.list_records(project_id)
        index = {r["entity_id"]: r for r in records}
        handles = {}
        for rid in index:
            h = self.register.handle(rid)
            if h in handles:
                fail("ambiguous_handle", "Short handle collision; use canonical identity.")
            handles[h] = rid
        return project, index, handles

    @staticmethod
    def _resolve_id(ref: str, index: dict, handles: dict) -> str:
        if not isinstance(ref, str):
            fail("invalid_reference", "Reference must be a string.")
        ref = _read_ref(ref)
        rid = handles.get(ref) if ref.startswith("@") else identity(ref)
        if rid not in index:
            fail("reference_not_found", "Reference is absent from the selected project.", ref=ref)
        return rid

    def dependents(self, project_id: str, ref: str, depth: int | None = None,
                   max_bytes: int = DEFAULT_BUDGET) -> dict:
        """Trace recorded uses without broadening the context of a normal bundle."""
        integer(max_bytes, "max_bytes", 512, MAX_BUDGET)
        if depth is not None:
            integer(depth, "depth", 1, 1000)
        # Resolve identity first. All versions and links come from one subsequent
        # list_records read, including the root's possibly newer revision.
        root = self.register.get(_read_ref(ref), project_id=project_id)["entity_id"]
        return registered_uses(self.register.list_records(project_id), root, depth)

    def bundle(self, project_id: str, task: str, query: str = "", scope: str = "",
               refs: list[str] | None = None, required_kinds: list[str] | None = None,
               max_bytes: int = DEFAULT_BUDGET, guide: bool = False) -> dict:
        if type(guide) is not bool:
            fail("invalid_argument", "guide must be boolean.")
        self._query_args(query, scope, required_kinds)
        integer(max_bytes, "max_bytes", 512, MAX_BUDGET)
        if not isinstance(task, str) or not task.strip() or len(task) > 4000:
            fail("invalid_argument", "task must be a nonempty string of at most 4000 characters.")
        refs = strings([] if refs is None else refs, "refs")
        project, index, handles = self._index(project_id)
        reasons: dict[str, list[str]] = {}
        mandatory: set[str] = set()
        missing: list[dict] = []
        for ref in refs:
            try:
                rid = self._resolve_id(ref, index, handles)
            except ContinuityError as exc:
                if exc.code != "reference_not_found":
                    raise
                missing.append({"ref": ref, "reason": "explicit_reference_not_found"})
                continue
            reasons[rid] = ["explicit_reference"]
            mandatory.add(rid)
        ranked = []
        for rid, record in index.items():
            if not scope_matches(record["scope"], scope):
                continue
            if record["status"] == "superseded" and rid not in mandatory:
                continue
            score, why = _score(record, query)
            if record["required"]:
                reasons.setdefault(rid, []).append("required_in_scope")
                mandatory.add(rid)
            if score and (query or not refs):
                reasons.setdefault(rid, []).extend(why)
                ranked.append((score, rid))
                if record["kind"] == "debt" and record["status"] not in {"resolved", "superseded"}:
                    mandatory.add(rid)
        replacements: dict[str, list[str]] = {}
        outdated_targets: dict[str, list[dict]] = {}
        inbound_conflicts: dict[str, list[str]] = {}
        for rid, record in index.items():
            for relation in record["relations"]:
                target = identity(relation["ref"])
                if relation["type"] == "supersedes":
                    # Retiring a replacement does not erase its lineage: old
                    # references still need that edge to reach later successors.
                    replacements.setdefault(target, []).append(rid)
                    prior, expected = index.get(target), relation.get("revision")
                    if (prior and expected is not None and prior["revision"] != expected
                            and prior["status"] != "superseded"):
                        # A replacement of revision N does not decide what to
                        # do with N+1. Keep both available for review.
                        outdated_targets.setdefault(target, []).append({
                            "type": "supersession_revision_changed", "source": rid,
                            "target": target, "expected_revision": expected,
                            "current_revision": prior["revision"],
                        })
                if relation["type"] == "conflicts_with" and record["status"] != "superseded":
                    inbound_conflicts.setdefault(target, []).append(rid)
        substitutions, replacement_conflicts = [], []
        replacement_cache: dict[str, tuple[list[str], int]] = {}
        cyclic_replacements: set[str] = set()
        replacement_expansions = 0

        def replacement_targets(rid: str, trail: tuple[str, ...] = ()) -> list[str]:
            nonlocal replacement_expansions
            if rid in trail:
                # A cycle depends on the current path. Neither it nor an
                # ancestor that reaches it can reuse a path-independent result.
                cyclic_replacements.update(trail)
                item = {"type": "supersession_cycle", "source": rid, "targets": list(trail)}
                if item not in replacement_conflicts:
                    replacement_conflicts.append(item)
                return [rid]
            if len(trail) >= 100:
                fail("selection_limit_exceeded", "Supersession chain exceeds 100 records.")
            if rid in replacement_cache:
                targets, depth = replacement_cache[rid]
                if len(trail) + depth >= 100:
                    fail("selection_limit_exceeded", "Supersession chain exceeds 100 records.")
                return targets
            replacement_expansions += 1
            if replacement_expansions > 10_000:
                fail("selection_limit_exceeded", "Supersession graph exceeds 10000 uncached expansions.")
            successors = sorted(set(replacements.get(rid, [])))
            if not successors:
                replacement_cache[rid] = ([rid], 0)
                return [rid]
            if len(successors) > 1:
                item = {"type": "ambiguous_replacement", "source": rid, "targets": successors}
                if item not in replacement_conflicts:
                    replacement_conflicts.append(item)
            for mismatch in outdated_targets.get(rid, ()):
                if mismatch not in replacement_conflicts:
                    replacement_conflicts.append(mismatch)
            targets = [rid] if len(successors) > 1 or rid in outdated_targets else []
            for successor in successors:
                item = {"from": rid, "to": successor, "reason": "declared_supersedes"}
                if item not in substitutions:
                    substitutions.append(item)
                targets.extend(replacement_targets(successor, trail + (rid,)))
            targets = sorted(set(targets))
            if rid not in cyclic_replacements:
                depth = max(replacement_cache[successor][1] + 1 for successor in successors)
                replacement_cache[rid] = (targets, depth)
            return targets

        roots, root_mandatory = reasons, mandatory
        reasons, mandatory = {}, set()
        queue: list[str] = []

        def include(rid: str, reason: list[str], required: bool = False) -> None:
            if rid not in reasons:
                reasons[rid] = []
                queue.append(rid)
            reasons[rid].extend(reason)
            if required:
                mandatory.add(rid)
            if len(reasons) > 1000:
                fail("selection_limit_exceeded", "Relationship closure exceeds 1000 records.")

        for rid, why in roots.items():
            for target in replacement_targets(rid):
                include(target, why + (["replacement_of:" + rid] if rid != target else []), rid in root_mandatory)
        edges: list[dict] = []
        while queue:
            rid = queue.pop(0)
            for relation in index[rid]["relations"]:
                original = identity(relation["ref"])
                kind = relation["type"]
                targets = [original] if kind in {"candidate_ref", "supersedes"} else replacement_targets(original)
                for target in targets:
                    edge = {"source": rid, "type": kind, "target": target,
                            "declared_target": original, "expected_revision": relation.get("revision")}
                    if edge not in edges:
                        edges.append(edge)
                    if kind == "candidate_ref":
                        continue
                    if target not in index:
                        item = {"ref": target, "from": rid, "reason": "unresolved_" + kind}
                        if item not in missing:
                            missing.append(item)
                        continue
                    if kind != "supersedes":
                        include(target, ["relation:" + kind + ":" + rid])
            # A declared conflict is relevant whichever endpoint was selected.
            for other in sorted(inbound_conflicts.get(rid, [])):
                for target in replacement_targets(other):
                    include(target, ["incoming_conflict:" + rid])
        for kind in required_kinds or []:
            candidates = [rid for rid in reasons if index[rid]["kind"] == kind]
            if not candidates:
                missing.append({"kind": kind, "reason": "required_kind_missing"})
            mandatory.update(candidates)
        # Open decisions/tasks/debts and all conflicting alternatives must not
        # disappear during budget reduction. Propagate after collecting them.
        mandatory.update(rid for rid in reasons if index[rid]["status"] == "open" or
                         (index[rid]["kind"] == "debt" and index[rid]["status"] not in {"resolved", "superseded"}))
        for edge in edges:
            if edge["type"] == "conflicts_with":
                mandatory.update(rid for rid in (edge["source"], edge["target"]) if rid in reasons)
        changed = True
        while changed:
            changed = False
            for edge in edges:
                if edge["source"] in mandatory and edge["type"] in {"depends_on", "derived_from", "conflicts_with"} and edge["target"] in reasons and edge["target"] not in mandatory:
                    mandatory.add(edge["target"])
                    changed = True
        if not reasons:
            missing.append({"reason": "no_matching_records", "query": query, "scope": scope})
        ranked = [(score, rid) for score, rid in ranked if rid in reasons]
        freshness = {}
        for rid in reasons:
            checks = self._evidence_checks(project, index[rid]["evidence"])
            freshness[rid] = {"status": "unverified" if not checks else ("current" if all(c["status"] == "current" for c in checks) else "stale"),
                              "evidence": checks, "dependency_stale": [], "dependency_changes": []}
        for edge in edges:
            if edge["type"] not in {"depends_on", "derived_from"}:
                continue
            original = edge["declared_target"]
            actual = index[original]["revision"] if original in index else None
            expected = edge["expected_revision"]
            if original != edge["target"] or expected is None or expected != actual:
                state = freshness[edge["source"]]
                state["status"] = "stale"
                state["dependency_changes"].append({"ref": original, "expected_revision": expected,
                                                     "current_revision": actual, "effective_ref": edge["target"],
                                                     "reason": "dependency_replaced" if original != edge["target"] else ("dependency_unpinned" if expected is None else "dependency_revision_changed")})
        changed = True
        while changed:
            changed = False
            for edge in edges:
                a, b = edge["source"], edge["target"]
                if edge["type"] in {"depends_on", "derived_from"} and a in freshness and b in freshness and freshness[b]["status"] != "current":
                    if b not in freshness[a]["dependency_stale"]:
                        freshness[a]["dependency_stale"].append(b)
                    if freshness[a]["status"] != "stale":
                        freshness[a]["status"] = "stale"
                        changed = True
        # Facts requiring follow-up remain in the manifest even when optional
        # context records are omitted; budget cannot conceal them.
        manifest = {
            "consulted": [], "omitted": [], "missing": missing,
            "inferred": [{"ref": rid, "status": index[rid]["status"], "uncertainty": index[rid]["uncertainty"]} for rid in sorted(reasons) if index[rid]["status"] in {"draft", "inferred"} or index[rid]["uncertainty"]],
            "unresolved": [{"ref": rid, "status": index[rid]["status"]} for rid in sorted(reasons) if index[rid]["status"] not in {"confirmed", "resolved"}],
            "stale_candidates": [{"ref": rid, **freshness[rid]} for rid in sorted(reasons) if freshness[rid]["status"] != "current"],
            "conflicts": [e for e in edges if e["type"] == "conflicts_with"] + replacement_conflicts,
            "debt": [{"ref": rid, "status": index[rid]["status"], "current_state": index[rid]["record_surface"]["current_state"], "action": index[rid]["record_surface"]["action"]} for rid in sorted(reasons) if index[rid]["kind"] == "debt" and index[rid]["status"] not in {"resolved", "superseded"}],
            "relations": edges,
            "substitutions": substitutions,
        }
        mandatory.update(x["ref"] for x in manifest["debt"])
        order = sorted(mandatory) + [rid for _, rid in sorted(ranked, key=lambda v: (-v[0], v[1])) if rid not in mandatory]
        order += [rid for rid in sorted(reasons) if rid not in order]
        selected = list(sorted(mandatory))
        data = {"schema_version": "continuity-bundle/v1", "project_id": project_id, "task": task,
                "generated_at": utc_now(), "selection_method": "explicit references, scope, lexical match and declared relations",
                "records": [], "manifest": manifest, "concentrated_context": [],
                "read_elision": {}, "budget": {"unit": "canonical JSON UTF-8 bytes", "limit_bytes": max_bytes, "used_bytes": 0}}

        def render(ids: list[str]) -> None:
            data["records"] = []
            data["concentrated_context"] = []
            for rid in ids:
                record = index[rid]
                surface = self._surface(record)
                surface.update({"contracts": record["contracts"], "uncertainty": record["uncertainty"],
                                "author": record["author"],
                                "evidence": evidence_metadata(record), "freshness": freshness[rid],
                                "relations": record["relations"], "required": rid in mandatory,
                                "selection_reason": sorted(set(reasons[rid]))})
                # Surface already contains the text once. Context entries point
                # into that content instead of copying it into a second prose blob.
                data["records"].append(surface)
                data["concentrated_context"].append({"handle": surface["handle"], "label": surface["label"],
                                                     "content_ref": f"records/{len(data['records']) - 1}/record_surface"})
            manifest["consulted"] = [{"ref": rid, "revision": index[rid]["revision"]} for rid in ids]
            manifest["omitted"] = [{"ref": rid, "reason": "output_budget", "required": False} for rid in order if rid not in ids]
            triggers = []
            for field in ("missing", "inferred", "stale_candidates", "conflicts", "debt", "unresolved"):
                if manifest[field]:
                    triggers.append(field)
            if manifest["omitted"]:
                triggers.append("omitted_context")
            data["read_elision"] = {
                "status": "not_supported" if missing else ("partial" if triggers else "supported"),
                "safe_without_detail_read": ["Orientation to the included current state, declared uncertainty and recorded next action."],
                "must_read_detail_when": ["Before source edits or changing a specification/decision.", "Before relying on a missing, inferred, stale, conflicting or omitted item."],
                "active_reasons": triggers,
                "truth_boundary": "Source hashes measure local bytes; confirmed is author-declared and is not human acceptance.",
            }
            _measure_budget("bundle", data)

        render(selected)
        if data["budget"]["used_bytes"] > max_bytes:
            fail("budget_too_small", "Required context and disclosure metadata cannot fit; increase max_bytes or narrow scope.",
                 required_bytes=data["budget"]["used_bytes"], max_bytes=max_bytes, mandatory_refs=sorted(mandatory))
        for rid in order:
            if rid in selected:
                continue
            render(selected + [rid])
            if data["budget"]["used_bytes"] <= max_bytes:
                selected.append(rid)
        render(selected)
        if guide:
            from .guidance import for_bundle
            # Keep exactly the same records, manifest and read-elision decision.
            data["guidance"] = for_bundle(data, query)
            size = _measure_budget("bundle", data)
            if size > max_bytes:
                fail("budget_too_small", "Increase max_bytes or retry without guide.",
                     required_bytes=size, max_bytes=max_bytes)
        return data

    def resolve(self, project_id: str, refs: list[str], fields: list[str] | None = None,
                max_bytes: int = DEFAULT_BUDGET) -> dict:
        strings(refs, "refs", 100)
        allowed = {"entity_id", "handle", "label", "kind", "status", "scope", "revision", "record_surface", "contracts", "uncertainty", "evidence", "relations", "tags", "author"}
        fields = fields if fields is not None else ["handle", "label", "kind", "status", "revision", "record_surface"]
        strings(fields, "fields")
        if set(fields) - allowed:
            fail("invalid_argument", "Unknown projection fields.", fields=fields)
        _, index, handles = self._index(project_id)
        results, missing = [], []
        for ref in refs:
            try:
                record = index[self._resolve_id(ref, index, handles)]
            except ContinuityError as exc:
                if exc.code != "reference_not_found":
                    raise
                missing.append(ref)
                continue
            enriched = {**record, "handle": self.register.handle(record["entity_id"]), "evidence": evidence_metadata(record)}
            results.append({field: enriched[field] for field in fields})
        return {"results": results, "missing": missing, "resolution_status": "partial" if missing else "complete"}

    def read(self, project_id: str, ref: str, evidence_index: int | None = None,
             revision: int | None = None, start_line: int = 1, line_count: int = 40,
             max_bytes: int = DEFAULT_BUDGET, allow_changed: bool = False,
             body_only: bool = False, stored_source: bool = False) -> dict:
        integer(max_bytes, "max_bytes", 512, MAX_BUDGET)
        if revision is not None:
            integer(revision, "revision", 1, 2147483647)
        record = self.register.get(_read_ref(ref), project_id=project_id, revision=revision)
        if any(type(v) is not bool for v in (allow_changed, body_only, stored_source)):
            fail("invalid_argument", "Read switches must be boolean.")
        if stored_source and evidence_index is None:
            fail("invalid_argument", "stored_source requires evidence_index.")
        if body_only and evidence_index is not None:
            fail("invalid_argument", "body_only and evidence_index are separate read modes.")
        if body_only:
            return self._stored_excerpt(record, record["body"], start_line, line_count, max_bytes)
        if evidence_index is None:
            return {"record": record, "source_mode": "immutable_stored_revision", "not_live_source": True}
        integer(evidence_index, "evidence_index", 0, max(0, len(record["evidence"]) - 1))
        if evidence_index >= len(record["evidence"]):
            fail("evidence_not_found", "Record has no evidence at that index.")
        if stored_source:
            return self._stored_excerpt(record, record["evidence"][evidence_index]["text"], start_line, line_count, max_bytes,
                                        evidence=record["evidence"][evidence_index])
        # The adapter budgets its own JSON object. Subtract only the bytes
        # outside that object, including the actual UUID and revision.
        data = {"ref": record["entity_id"], "revision": record["revision"], "source": None}
        overhead = json_bytes(envelope("read", data)) - json_bytes(None)
        try:
            data["source"] = read_excerpt(
                self._live_root(self.register.project(project_id)), record["evidence"][evidence_index],
                start_line=start_line, line_count=line_count,
                max_bytes=max_bytes - overhead, allow_changed=allow_changed,
            )
        except ContinuityError as exc:
            if exc.code != "budget_insufficient":
                raise
            detail = {**exc.detail, "max_bytes": max_bytes,
                      "required_bytes": exc.detail["required_bytes"] + overhead}
            raise ContinuityError(exc.code, str(exc), detail, exc.hint) from exc
        return data

    @staticmethod
    def _stored_excerpt(record: dict, text: str, start_line: int, line_count: int,
                        max_bytes: int, evidence: dict | None = None) -> dict:
        integer(start_line, "start_line", 1, 2147483647)
        integer(line_count, "line_count", 1, 500)
        lines = text.splitlines(keepends=True)
        if start_line > max(1, len(lines)):
            fail("line_range_invalid", "start_line is outside the stored text.")
        data = {"ref": record["entity_id"], "revision": record["revision"], "source_mode": "immutable_stored_revision",
                "not_live_source": True, "text": "", "start_line": start_line, "end_line": start_line - 1,
                "total_lines": len(lines), "next_line": None, "truncated": False}
        if evidence:
            data["evidence"] = {k: v for k, v in evidence.items() if k != "text"}
        for pos in range(start_line - 1, min(len(lines), start_line - 1 + line_count)):
            candidate = {**data, "text": data["text"] + lines[pos], "end_line": pos + 1,
                         "truncated": pos + 1 < len(lines), "next_line": pos + 2 if pos + 1 < len(lines) else None}
            if json_bytes(envelope("read", candidate)) > max_bytes:
                if not data["text"]:
                    fail("budget_too_small", "The first stored line cannot fit in the response budget.")
                break
            data = candidate
        return data

    def history(self, project_id: str, ref: str, max_bytes: int = DEFAULT_BUDGET) -> dict:
        return {"revisions": [{**self._surface(r), "created_at": r["created_at"], "updated_at": r["updated_at"],
                               "evidence": evidence_metadata(r)} for r in self.register.history(_read_ref(ref), project_id=project_id)]}

    def check(self, project_id: str) -> dict:
        integrity = self.register.check_integrity()
        project, index, _ = self._index(project_id)
        records = []
        for rid, record in sorted(index.items()):
            checks = self._evidence_checks(project, record["evidence"])
            missing = [r for r in record["relations"] if identity(r["ref"]) not in index]
            records.append({"ref": rid, "revision": record["revision"], "evidence": checks,
                            "freshness": "unverified" if not checks else ("current" if all(c["status"] == "current" for c in checks) else "stale"),
                            "missing_relations": missing})
        return {"records": records, "checked_at": utc_now(), "record_count": len(records), "integrity": integrity}

    def export(self) -> dict:
        return self.register.export_data()

    def migrate_v0(self, project_id: str, patterns: list[str], scope: str,
                   dry_run: bool = False) -> dict:
        from continuity_concentrator.migration import migrate_v0
        self._live_root(self.register.project(project_id))
        return migrate_v0(self.register, project_id, patterns, scope=scope, dry_run=dry_run)

    def restore(self, backup: dict) -> dict:
        return self.register.import_data(backup)

    def relocate(self, project_id: str, new_root: str | None = None, expected_root: str | None = None,
                 ref: str | None = None, new_path: str | None = None,
                 expected_revision: int | None = None) -> dict:
        if new_root is not None:
            if not expected_root or any(v is not None for v in (ref, new_path, expected_revision)):
                fail("invalid_argument", "Project relocation requires expected_root and no source relocation fields.")
            return self.register.relocate_project(project_id, Path(new_root), expected_root=expected_root)
        if not ref or not new_path or expected_revision is None or expected_root is not None:
            fail("invalid_argument", "Source relocation requires ref, new_path and expected_revision.")
        record = self.register.get(ref, project_id=project_id)
        if not record["origin"] or record["origin"]["kind"] != "file":
            fail("invalid_argument", "Source relocation requires a file-origin record.")
        source = snapshot_source(self._live_root(self.register.project(project_id)), new_path)
        old_path = record["origin"]["path"]
        others = self.register.list_records(project_id)
        if record["kind"] == "source" and any(r["kind"] == "source" and r["entity_id"] != record["entity_id"] and r.get("origin") and r["origin"]["path"] == source["path"] for r in others):
            fail("source_locator_conflict", "The new source path already belongs to another record.")
        prior_source = self._origin_evidence(record)
        if source["sha256"] != prior_source["sha256"]:
            fail("source_content_changed", "Relocation requires identical source bytes; capture a deliberate revision for content changes.")
        record["origin"]["path"] = source["path"]
        record["evidence"] = [source if e["path"] == old_path else e for e in record["evidence"]]
        record["record_surface"]["detail_refs"] = [source["path"] if p == old_path else p for p in record["record_surface"]["detail_refs"]]
        if record["record_surface"]["context"] == f"Literal source snapshot: {old_path}":
            record["record_surface"]["context"] = f"Literal source snapshot: {source['path']}"
        old_label = old_path if len(old_path) <= 500 else "…" + old_path[-499:]
        if record["label"] == old_label:
            record["label"] = source["path"] if len(source["path"]) <= 500 else "…" + source["path"][-499:]
        updated = self.register.put(record, project_id=project_id, expected_revision=expected_revision)
        return {"record": self._surface(updated), "old_path": old_path, "new_path": source["path"]}


OPERATIONS = {"guide", "dependents", "note", "init", "project_add", "projects", "capture", "update", "ingest", "search", "source_changes", "bundle", "resolve", "read", "history", "check", "export", "restore", "relocate", "migrate_v0",
              "code_note_init", "code_note_read", "code_note_sync"}
BUDGETED = {"guide", "dependents", "search", "source_changes", "bundle", "resolve", "read", "history", "code_note_read"}


def _measure_budget(operation: str, data: dict) -> int:
    budget = data.get("budget")
    if not isinstance(budget, dict):
        return json_bytes(envelope(operation, data))
    for _ in range(10):
        size = json_bytes(envelope(operation, data))
        if budget["used_bytes"] == size:
            return size
        budget["used_bytes"] = size
    return json_bytes(envelope(operation, data))


def invoke(store: Path | str | None, operation: str, arguments: dict | None = None) -> dict:
    """Return the shared CLI/MCP envelope; caller chooses transport and exit code."""
    operation = operation.replace("-", "_") if isinstance(operation, str) else "invalid"
    try:
        if operation not in OPERATIONS:
            fail("unknown_operation", "Unknown continuity operation.", operation=operation)
        if arguments is None:
            arguments = {}
        if not isinstance(arguments, dict):
            fail("invalid_argument", "Operation arguments must be an object.")
        budget = arguments.get("max_bytes", DEFAULT_BUDGET)
        if operation == "guide":
            from .guidance import guide as method
            if ("text" in arguments) == ("term" in arguments):
                fail("invalid_argument", "Supply exactly one of text or term.")
            arguments = {k: v for k, v in arguments.items() if k != "max_bytes"}
        else:
            if store is None:
                fail("store_not_configured", "Select a register for this operation.")
            method = getattr(ContinuityService(store), operation)
        try:
            inspect.signature(method).bind(**arguments)
        except TypeError as exc:
            fail("invalid_argument", str(exc))
        if operation in BUDGETED:
            integer(budget, "max_bytes", 512, MAX_BUDGET)
        result = method(**arguments)
        response = envelope(operation, result)
        if operation in BUDGETED:
            size = _measure_budget(operation, result)
            if size > budget:
                fail("budget_too_small", "Result exceeds max_bytes; request fewer fields, fewer records or more bytes.", required_bytes=size, max_bytes=budget)
        return response
    except ContinuityError as exc:
        return envelope(operation, error={"code": exc.code, "message": str(exc),
                                         "detail": getattr(exc, "detail", None) or {},
                                         "hint": getattr(exc, "hint", None) or "Inspect the request and explicit project/store boundary, then retry."})
    except (OSError, ValueError, TypeError, KeyError, IndexError) as exc:
        return envelope(operation, error={"code": "operation_failed", "message": str(exc),
                                         "detail": {"exception_type": type(exc).__name__},
                                         "hint": "Check input, filesystem access and store integrity."})
