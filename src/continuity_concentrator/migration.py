"""Explicit, atomic v0-to-v1 migration with original evidence retained.

Unsupported relationship meanings remain visible uncertainty, never guessed
dependencies. Replays preserve snapshots and reject changes to curated records.
"""
from __future__ import annotations

import copy
import hashlib
import json
import re
import uuid
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from .paths import SCHEMAS_DIR
from .records import ContinuityError, UUID_PATTERN, canonical_json, identity, normalize_record
from .register import Register
from .sources import discover_sources, snapshot_source


PROFILE = "continuity-v0-migration/v1"
SCHEMAS = {
    "continuity-fragment/v0": "continuity-fragment-v0.schema.json",
    "continuity-node/v0": "continuity-node-v0.schema.json",
    "continuity-folio/v0": "continuity-folio-v0.schema.json",
    "continuity-debt/v0": "continuity-debt-v0.schema.json",
    "activation-decision-record/v0": "activation-decision-record-v0.schema.json",
    "continuity-relation/v0": "continuity-relation-v0.schema.json",
    "continuity-atlas/v0": "continuity-atlas-v0.schema.json",
    "continuity-view/v0": "continuity-view-v0.schema.json",
}
SUPPORTED_EDGES = {"depends_on", "conflicts_with", "supersedes", "derived_from"}
REFERENCE_FIELDS = {"related", "parent", "children", "relation_refs", "debt_refs", "node_refs",
                    "folio_refs", "entry_node", "atlas_ref"}


class _UniqueLoader(yaml.SafeLoader):
    pass


def _unique_mapping(loader, node, deep=False):
    mapping = {}
    for key_node, value_node in node.value:
        key = loader.construct_object(key_node, deep=deep)
        if not isinstance(key, str) or key in mapping:
            raise ContinuityError("migration_input_invalid", "Legacy mappings require unique string keys.")
        mapping[key] = loader.construct_object(value_node, deep=deep)
    return mapping


_UniqueLoader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _unique_mapping)


def _load(snapshot: dict) -> dict:
    try:
        payload = yaml.load(snapshot["text"], Loader=_UniqueLoader)
    except (yaml.YAMLError, ValueError, RecursionError) as error:
        if isinstance(error, ContinuityError):
            raise
        raise ContinuityError("migration_input_invalid", "Legacy source is not an unambiguous YAML/JSON object.",
                              {"source": snapshot["path"]}) from error
    if not isinstance(payload, dict) or not isinstance(payload.get("schema_version"), str):
        raise ContinuityError("migration_input_invalid", "Legacy source needs an explicit schema_version.",
                              {"source": snapshot["path"]})
    schema_name = SCHEMAS.get(payload["schema_version"])
    if schema_name is None:
        raise ContinuityError("migration_schema_unsupported", "This legacy schema has no supported identity-preserving projection.",
                              {"source": snapshot["path"], "schema_version": payload["schema_version"]})
    try:
        schema = json.loads((SCHEMAS_DIR / schema_name).read_text(encoding="utf-8"))
        validator = Draft202012Validator(schema)
        errors = list(validator.iter_errors(payload))
    except (OSError, ValueError) as error:
        raise ContinuityError("migration_schema_unavailable", "Bundled legacy schema cannot be loaded.",
                              {"schema": schema_name}) from error
    if errors:
        raise ContinuityError("migration_schema_invalid", "Legacy source does not match its declared schema.",
                              {"source": snapshot["path"], "errors": [error.message for error in errors]})
    try:
        canonical_json(payload)
    except (TypeError, ValueError, RecursionError) as error:
        raise ContinuityError("migration_input_invalid", "Legacy structure must also have a lossless JSON representation.",
                              {"source": snapshot["path"]}) from error
    return payload


def _legacy_status(payload: dict, family: str) -> str:
    return payload.get("decision_status" if family == "activation-decision-record/v0" else "status", "draft")


def _status(old: str, family: str) -> str:
    if old in {"draft", "inferred", "confirmed", "open", "superseded"}:
        return old
    if old == "closed" and family == "continuity-debt/v0":
        return "resolved"
    if old in {"pending", "deferred"}:
        return "open"
    return "draft"


def _file_reference(ref: Any) -> bool:
    if not isinstance(ref, str) or "://" in ref:
        return False
    return "/" in ref or Path(ref).suffix.lower() in {".md", ".json", ".yaml", ".yml", ".py", ".toml", ".txt"}


def _detail_refs(payload: dict) -> tuple[list[str], list[str]]:
    """Retain every reference while separately selecting local file evidence."""
    refs = list(payload.get("detail_refs", []))
    refs += payload.get("record_surface", {}).get("detail_refs", [])
    refs += payload.get("evidence_refs", [])
    refs += payload.get("basis", [])
    declared_kinds: dict[str, set[str]] = {}
    for item in payload.get("evidence", []):
        ref = item.get("ref", item.get("evidence_source"))
        if isinstance(ref, str):
            refs.append(ref)
            kind = item.get("type", item.get("evidence_kind"))
            if isinstance(kind, str):
                declared_kinds.setdefault(ref, set()).add(kind)
    for item in payload.get("attachments", []):
        refs.append(item["ref"])
        declared_kinds.setdefault(item["ref"], set()).add(item["kind"])
    details = list(dict.fromkeys(refs))
    file_refs = []
    for ref in details:
        kinds = declared_kinds.get(ref, set())
        # Explicit file declarations survive suffixless paths. Commands and URLs
        # remain references even when duplicated in an untyped detail_refs list.
        # Other legacy kinds keep the existing path heuristic for compatibility.
        if "file" in kinds or (not kinds.intersection({"command", "url"}) and _file_reference(ref)):
            file_refs.append(ref)
    return details, file_refs


def _references(payload: dict) -> list[tuple[str, str]]:
    refs = []
    for field in sorted(REFERENCE_FIELDS):
        values = payload.get(field, [])
        if isinstance(values, str):
            values = [values]
        if isinstance(values, list):
            refs.extend((field, ref) for ref in values if isinstance(ref, str))
    return refs


def _surface(payload: dict, family: str, container: dict, legacy_id: str) -> dict:
    if "record_surface" in payload:
        return copy.deepcopy(payload["record_surface"])
    if family in {"continuity-node/v0", "continuity-view/v0"}:
        return {key: copy.deepcopy(payload[key]) for key in ("context", "current_state", "action", "detail_refs")}
    if family == "continuity-fragment/v0":
        context = payload["subject"]["name"]
        if payload.get("rationale"):
            context += "\n" + "\n".join(payload["rationale"])
        return {"context": context, "current_state": payload["summary"],
                "action": "Review this preserved v0 declaration and its unresolved evidence before relying on it.", "detail_refs": []}
    if family == "continuity-debt/v0":
        return {"context": container["task"], "current_state": payload["summary"] + "\n" + payload["impact"],
                "action": payload["next_action"], "detail_refs": []}
    if family == "continuity-relation/v0":
        return {"context": payload["reason"], "current_state": payload["effect"],
                "action": "Review the original relation type, endpoints and evidence before confirming a current dependency.", "detail_refs": []}
    raise ContinuityError("migration_surface_missing", "Legacy object has no supported continuation surface.", {"legacy_id": legacy_id})


def _marker(record: dict) -> dict | None:
    try:
        body = json.loads(record["body"])
        marker = body.get("migration")
        if isinstance(marker, dict) and marker.get("schema_version") == PROFILE:
            return marker
    except (ValueError, TypeError, KeyError, AttributeError):
        pass
    return None


def _digest(record: dict) -> str:
    core = normalize_record(record, record["project_id"])
    body = json.loads(core["body"])
    body["migration"].pop("projection_sha256", None)
    core["body"] = canonical_json(body)
    return hashlib.sha256(canonical_json(core).encode("utf-8")).hexdigest()


def _note(record: dict, claim: str, kind: str = "unverified") -> None:
    item = {"kind": kind, "claim": claim}
    if item not in record["uncertainty"]:
        record["uncertainty"].append(item)


def migrate_v0(register: Register, project_id: str, patterns: list[str], *, scope: str, dry_run=False) -> dict:
    if not isinstance(scope, str) or not scope.strip() or len(scope) > 500:
        raise ContinuityError("migration_scope_required", "Supply an explicit nonempty fallback scope, at most 500 characters.")
    if type(dry_run) is not bool:
        raise ContinuityError("invalid_request", "dry_run must be a boolean.")
    backup = register.export_data()
    projects = {item["project_id"]: item for item in backup["projects"]}
    if project_id not in projects:
        raise ContinuityError("project_not_found", "Migration project binding does not exist.")
    root = Path(projects[project_id]["root"])
    discovery = discover_sources(root, patterns)
    if not discovery["paths"]:
        raise ContinuityError("migration_no_sources", "No supported source files remained after explicit discovery.",
                              {"excluded": discovery["excluded"]})
    snapshots: dict[str, dict] = {}

    def snapshot(path):
        if path not in snapshots:
            snapshots[path] = snapshot_source(root, path)
        return snapshots[path]

    entries = []
    for path in discovery["paths"]:
        original = snapshot(path)
        container = _load(original)
        family = container["schema_version"]
        payloads = container["items"] if family == "continuity-debt/v0" else [container]
        for position, payload in enumerate(payloads):
            legacy_id = payload.get("id", payload.get("decision_id"))
            if not isinstance(legacy_id, str) or not legacy_id.strip():
                raise ContinuityError("migration_identity_missing", "Legacy object lacks a declared entity identity.", {"source": path})
            entries.append({"source": path, "pointer": f"/items/{position}" if family == "continuity-debt/v0" else "",
                            "schema": family, "legacy_id": legacy_id, "payload": payload, "container": container})
    by_old_id = {}
    by_new_id = {}
    namespace = uuid.UUID(backup["store_id"])
    for entry in entries:
        old_id = entry["legacy_id"]
        new_id = identity(old_id) if re.fullmatch(UUID_PATTERN, old_id) else str(uuid.uuid5(namespace, "v0\0" + project_id + "\0" + old_id))
        if old_id in by_old_id or new_id in by_new_id:
            raise ContinuityError("migration_identity_ambiguous", "Selected sources define duplicate or colliding legacy identities.",
                                  {"legacy_id": old_id, "entity_id": new_id})
        entry["entity_id"] = new_id
        by_old_id[old_id] = entry
        by_new_id[new_id] = entry
    latest = {}
    for record in backup["records"]:
        latest[record["entity_id"]] = record
    legacy_map = {entry["legacy_id"]: entry["entity_id"] for entry in entries}
    for record in latest.values():
        old_marker = _marker(record)
        if record["project_id"] != project_id or old_marker is None:
            continue
        old_id = old_marker.get("legacy_id")
        if not isinstance(old_id, str):
            raise ContinuityError("migration_identity_ambiguous", "Existing migration marker lacks a legacy identity.")
        if old_id in legacy_map and legacy_map[old_id] != record["entity_id"]:
            raise ContinuityError("migration_identity_ambiguous", "Existing migration map conflicts with selected identity.", {"legacy_id": old_id})
        legacy_map[old_id] = record["entity_id"]

    def resolve_legacy(ref):
        if ref in legacy_map:
            return legacy_map[ref]
        try:
            candidate = identity(ref)
        except ContinuityError:
            return None
        if candidate in by_new_id or (candidate in latest and latest[candidate]["project_id"] == project_id):
            return candidate
        return None

    records = {}
    expectations = {}
    unresolved = []
    for old_record in latest.values():
        marker = _marker(old_record)
        if (old_record["project_id"] == project_id and marker is not None
                and marker.get("source") in discovery["paths"] and marker.get("legacy_id") not in by_old_id):
            unresolved.append({"legacy_id": marker["legacy_id"], "ref": marker["source"],
                               "reason": "legacy_identity_removed_from_source_existing_revision_retained"})
    for entry in entries:
        payload, family = entry["payload"], entry["schema"]
        old_id, new_id = entry["legacy_id"], entry["entity_id"]
        previous = latest.get(new_id)
        if previous is not None:
            marker = _marker(previous)
            if (previous["project_id"] != project_id or previous.get("origin") != {"kind": "file", "path": entry["source"]}
                    or marker is None or marker.get("legacy_id") != old_id or marker.get("source") != entry["source"]
                    or marker.get("legacy_schema") != family or "migration:v0" not in previous["tags"]):
                raise ContinuityError("migration_identity_conflict", "Existing UUID is not this migration's source-bound record.",
                                      {"legacy_id": old_id, "entity_id": new_id})
            if marker.get("projection_sha256") != _digest(previous):
                raise ContinuityError("migration_record_modified", "Existing migrated record was edited; automatic replay will not overwrite it.",
                                      {"entity_id": new_id, "revision": previous["revision"]})
            absent = set(marker.get("applied_relation_ids", [])) - set(by_old_id)
            if absent:
                raise ContinuityError("migration_selection_incomplete", "Replay omitted relation sources previously projected into this record.",
                                      {"entity_id": new_id, "missing_legacy_ids": sorted(absent)})
            expectations[new_id] = previous["revision"]
        source_status = _legacy_status(payload, family)
        kind = {"design": "specification", "spec": "specification", "decision": "decision", "evidence": "evidence",
                "debt": "debt", "risk": "note"}.get(payload.get("kind"), "note") if family == "continuity-fragment/v0" else "note"
        if family == "continuity-debt/v0":
            kind = "debt"
        elif family == "activation-decision-record/v0":
            kind = "decision"
        surface = _surface(payload, family, entry["container"], old_id)
        label = payload.get("subject", {}).get("name", payload.get("title", payload.get("summary", old_id)))
        # Scope objects such as Atlas scope are retained in body; they are not v1 scope strings.
        original_scope = payload.get("subject", {}).get("scope", payload.get("scope"))
        details, file_refs = _detail_refs(payload)
        surface["detail_refs"] = list(dict.fromkeys(surface["detail_refs"] + details + [entry["source"]]))
        evidence = [snapshot(entry["source"])]
        for ref in file_refs:
            evidence.append(snapshot(ref))
        evidence = list({item["path"]: item for item in evidence}.values())
        if previous is not None:
            old_evidence = {item["path"]: item for item in previous["evidence"]}
            evidence = [old_evidence[item["path"]] if item["path"] in old_evidence and all(
                item[key] == old_evidence[item["path"]][key] for key in ("sha256", "size_bytes", "text")) else item for item in evidence]
        record = {"entity_id": new_id, "label": label, "kind": kind, "status": _status(source_status, family),
                  "scope": original_scope if isinstance(original_scope, str) else scope,
                  "record_surface": surface, "contracts": list(payload.get("contracts", [])) +
                      ["Legacy non-goal: " + text for text in payload.get("non_goals", [])],
                  "uncertainty": [], "evidence": copy.deepcopy(evidence), "relations": [],
                  "origin": {"kind": "file", "path": entry["source"]},
                  "author": "v0 migration; original author attribution remains in preserved source",
                  "tags": ["migration:v0", "legacy-id:" + old_id, "legacy-status:" + source_status],
                  "body": ""}
        _note(record, "Migration preserves v0 declarations; historical evidence freshness and human review were not re-established.")
        if source_status != record["status"]:
            _note(record, f"Original v0 status was {source_status}; v1 projection uses {record['status']} without adding confirmation.")
        for uncertain in payload.get("uncertainty", []):
            _note(record, f"Legacy {uncertain['status']}: {uncertain['claim']}",
                  "inferred" if uncertain["status"] == "inferred" else "unverified")
        for risk in payload.get("residual_risk", []):
            _note(record, "Legacy residual risk: " + risk)
        if family == "activation-decision-record/v0" and payload["pending_decision"]:
            record["status"] = "open"
            _note(record, "The original activation record retains pending_decision=true; migration makes no activation decision.")
        for field, ref in _references(payload):
            resolved = resolve_legacy(ref)
            if resolved is not None:
                surface["detail_refs"].append(resolved)
                _note(record, f"Legacy {field} reference {ref} is retained as a detail reference; no relationship meaning was inferred.")
            else:
                _note(record, f"Unresolved legacy {field} reference: {ref}", "missing")
                unresolved.append({"legacy_id": old_id, "ref": ref, "reason": "legacy_reference_unresolved"})
        surface["detail_refs"] = list(dict.fromkeys(surface["detail_refs"]))
        migration_marker = {"schema_version": PROFILE, "legacy_schema": family, "legacy_id": old_id,
                            "source": entry["source"], "source_pointer": entry["pointer"], "applied_relation_ids": []}
        record["body"] = canonical_json({"migration": migration_marker, "legacy": entry["container"]})
        records[new_id] = record
    # Two-pass edge projection: only explicit confirmed, representable relations.
    for entry in entries:
        if entry["schema"] != "continuity-relation/v0":
            continue
        edge = entry["payload"]
        source_id, target_id = resolve_legacy(edge["source"]), resolve_legacy(edge["target"])
        note_record = records[entry["entity_id"]]
        if edge["status"] == "confirmed" and edge["type"] in SUPPORTED_EDGES and source_id in records and target_id is not None:
            relation = {"type": edge["type"], "ref": target_id, "revision": None}
            source_record = records[source_id]
            if relation not in source_record["relations"]:
                source_record["relations"].append(relation)
            _note(source_record, f"Migrated relation {entry['legacy_id']} has no observed v1 target revision; explicit review/refresh is required.")
            source_record["record_surface"]["detail_refs"].append(entry["source"])
            # Relation evidence participates in source-record freshness too.
            source_record["evidence"] = list({item["path"]: item for item in
                source_record["evidence"] + note_record["evidence"]}.values())
            body = json.loads(source_record["body"])
            body["migration"]["applied_relation_ids"].append(entry["legacy_id"])
            source_record["body"] = canonical_json(body)
        else:
            reason = "Legacy edge is unresolved, unconfirmed, or has a relationship type unsupported by the v1 graph."
            _note(note_record, f"{edge['source']} --{edge['type']}--> {edge['target']}: {reason}")
            unresolved.append({"legacy_id": entry["legacy_id"], "ref": edge["target"], "reason": "legacy_edge_not_projected"})
    normalized = []
    for entry in entries:
        record = records[entry["entity_id"]]
        record["record_surface"]["detail_refs"] = list(dict.fromkeys(record["record_surface"]["detail_refs"]))
        previous = latest.get(entry["entity_id"])
        if previous is not None:
            old_evidence = {item["path"]: item for item in previous["evidence"]}
            record["evidence"] = [old_evidence[item["path"]] if item["path"] in old_evidence and all(
                item[key] == old_evidence[item["path"]][key] for key in ("sha256", "size_bytes", "text")) else item for item in record["evidence"]]
        record = normalize_record(record, project_id)
        body = json.loads(record["body"])
        body["migration"]["projection_sha256"] = _digest(record)
        record["body"] = canonical_json(body)
        normalized.append(record)
    actions = []
    for record in normalized:
        previous = latest.get(record["entity_id"])
        action = "create" if previous is None else ("unchanged" if normalize_record(previous, project_id) == record else "update")
        actions.append(action)
    saved = normalized if dry_run else register.put_many(normalized, project_id=project_id, expected_revisions=expectations)
    mapping = [{"schema": entry["schema"], "source": entry["source"], "source_pointer": entry["pointer"],
                "legacy_id": entry["legacy_id"], "entity_id": record["entity_id"], "status": record["status"],
                "operation": action, "revision": record.get("revision")}
               for entry, record, action in zip(entries, saved, actions)]
    return {"project_id": project_id, "dry_run": dry_run, "files": discovery["paths"], "excluded": discovery["excluded"],
            "mapping": mapping, "record_count": len(saved), "created": actions.count("create"),
            "updated": actions.count("update"), "unchanged": actions.count("unchanged"), "unresolved": unresolved}
