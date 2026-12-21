from __future__ import annotations

import base64
import hashlib
import json
import math
import re
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Callable

import yaml
from jsonschema import Draft202012Validator


from continuity_concentrator.paths import EXAMPLES_DIR, PROJECT_ROOT, SCHEMAS_DIR

REQUEST_SCHEMA = SCHEMAS_DIR / "continuity-reference-resolution-request-v0.schema.json"
RESPONSE_SCHEMA = SCHEMAS_DIR / "continuity-reference-resolution-response-v0.schema.json"

REFERENCE_CORPUS_PROFILE = "repo-local-canonical-examples/v0"
HANDLE_PROFILE = "source-qualified-sha256-base32-8/v0"

SOURCE_DIR_BY_FAMILY = {
    "fragments": EXAMPLES_DIR / "fragments",
    "nodes": EXAMPLES_DIR / "nodes",
    "relations": EXAMPLES_DIR / "relations",
    "views": EXAMPLES_DIR / "views",
    "debts": EXAMPLES_DIR / "debts",
    "atlases": EXAMPLES_DIR / "atlases",
    "folios": EXAMPLES_DIR / "folios",
    "folio_batches": EXAMPLES_DIR / "folio-batches",
    "decisions": EXAMPLES_DIR / "decisions",
}

SCHEMA_VERSION_BY_FAMILY = {
    "fragments": "continuity-fragment/v0",
    "nodes": "continuity-node/v0",
    "relations": "continuity-relation/v0",
    "views": "continuity-view/v0",
    "debts": "continuity-debt/v0",
    "atlases": "continuity-atlas/v0",
    "folios": "continuity-folio/v0",
    "folio_batches": "continuity-folio-batch/v0",
    "decisions": "activation-decision-record/v0",
}

DEFAULT_KIND_BY_FAMILY = {
    "fragments": "fragment",
    "nodes": "node",
    "relations": "relation",
    "views": "view",
    "debts": "debt",
    "atlases": "atlas",
    "folios": "folio",
    "folio_batches": "folio_batch",
    "decisions": "decision",
}

DEFAULT_FIELDS = ("handle", "label", "kind", "status")
DEFAULT_DEPTH = 0
DEFAULT_ITEM_LIMIT = 10
DEFAULT_RESULT_LIMIT = 20
HANDLE_RE = re.compile(r"^@[a-z2-7]{8}$")
FIELD_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_-]*(?:\.[A-Za-z_][A-Za-z0-9_-]*)*$")

_MISSING = object()


@dataclass(frozen=True)
class ReferenceRecord:
    entity_id: str
    identity_key: str
    source_family: str
    source_ref: str
    label: str | None
    label_source: str
    kind: str
    status: str
    schema_version: str
    payload: dict[str, Any]
    handle: str
    source_identity_noncanonical: bool = False


@dataclass(frozen=True)
class ReferenceIndex:
    records: tuple[ReferenceRecord, ...]
    by_identity: dict[str, tuple[ReferenceRecord, ...]]
    by_handle: dict[str, tuple[ReferenceRecord, ...]]


class ReferenceSourceError(ValueError):
    def __init__(
        self,
        *,
        code: str,
        message: str,
        detail: dict[str, object],
        hint: str,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.detail = detail
        self.hint = hint


def build_reference_resolution_response(
    request: dict[str, Any],
    *,
    source_dirs: dict[str, Path] | None = None,
    handle_builder: Callable[[str, str], str] | None = None,
) -> dict[str, object]:
    """Resolve repo-local canonical identities without writing source state."""
    request_errors = _validate_mapping(request, REQUEST_SCHEMA)
    if request_errors:
        return _error_response(
            code="input_schema_invalid",
            message="Request does not match continuity-reference-resolution-request/v0.",
            detail={"errors": request_errors},
            hint="Use docs/reference-resolution.md and examples/mcp/resolve_references.request.yaml.",
        )

    constraints = request.get("constraints", {})
    result_limit = int(constraints.get("result_limit", DEFAULT_RESULT_LIMIT))
    refs = [str(value) for value in request["refs"]]
    if len(refs) > result_limit:
        return _error_response(
            code="result_limit_exceeded",
            message="The requested reference count exceeds constraints.result_limit.",
            detail={"requested_count": len(refs), "result_limit": result_limit},
            hint="Raise result_limit deliberately or split the batch; v0 does not truncate silently.",
            include=request["source_scope"]["include"],
        )

    include = tuple(request["source_scope"]["include"])
    try:
        index = build_reference_index(
            include=include,
            source_dirs=source_dirs,
            handle_builder=handle_builder,
        )
    except ReferenceSourceError as error:
        return _error_response(
            code=error.code,
            message=error.message,
            detail=error.detail,
            hint=error.hint,
            include=include,
        )

    projection = request.get("projection", {})
    fields = tuple(projection.get("fields", DEFAULT_FIELDS))
    depth = int(projection.get("depth", DEFAULT_DEPTH))
    item_limit = int(projection.get("item_limit", DEFAULT_ITEM_LIMIT))
    results = [
        _resolve_one(
            input_index=input_index,
            value=value,
            index=index,
            fields=fields,
            depth=depth,
            item_limit=item_limit,
        )
        for input_index, value in enumerate(refs)
    ]

    resolved_count = sum(item["resolution_status"] == "resolved" for item in results)
    if resolved_count == len(results):
        resolution_status = "complete"
    elif resolved_count == 0:
        resolution_status = "unresolved"
    else:
        resolution_status = "partial"

    response: dict[str, object] = {
        "schema_version": "continuity-reference-resolution-response/v0",
        "tool": "resolve_references",
        "ok": True,
        "data": {
            "resolution_status": resolution_status,
            "counts": {
                "requested": len(results),
                "resolved": resolved_count,
                "unresolved": len(results) - resolved_count,
            },
            "results": results,
        },
        "error": None,
        "meta": _response_meta(include=include, indexed_entity_count=len(index.records)),
    }
    response_errors = _validate_mapping(response, RESPONSE_SCHEMA)
    if response_errors:
        return _error_response(
            code="response_generation_invalid",
            message="The generated reference-resolution response is invalid.",
            detail={"errors": response_errors},
            hint="Fix resolver output or the response schema before using this public surface.",
            include=include,
            indexed_entity_count=len(index.records),
        )
    return response


def build_reference_index(
    *,
    include: tuple[str, ...] | list[str] | None = None,
    source_dirs: dict[str, Path] | None = None,
    handle_builder: Callable[[str, str], str] | None = None,
) -> ReferenceIndex:
    selected_families = tuple(include or SOURCE_DIR_BY_FAMILY.keys())
    using_default_dirs = source_dirs is None
    directories = source_dirs or SOURCE_DIR_BY_FAMILY
    make_handle = handle_builder or build_short_handle
    records: list[ReferenceRecord] = []

    for family in sorted(selected_families):
        family_dir = directories.get(family)
        if family_dir is None:
            raise ReferenceSourceError(
                code="source_profile_invalid",
                message="The selected source family has no directory in the active corpus profile.",
                detail={"source_family": family},
                hint="Use a family declared by repo-local-canonical-examples/v0.",
            )
        if family_dir.is_symlink():
            raise ReferenceSourceError(
                code="source_scope_violation",
                message="A selected reference family directory is a symbolic link.",
                detail={"source_family": family, "source_ref": _display_path(family_dir)},
                hint="Use a regular repo-local family directory, not an indirect source root.",
            )
        if not family_dir.is_dir():
            raise ReferenceSourceError(
                code="source_family_missing",
                message="A selected repo-local reference family directory is missing.",
                detail={"source_family": family, "source_ref": _display_path(family_dir)},
                hint="Restore the family directory or remove it from source_scope.include.",
            )
        if using_default_dirs:
            _validate_default_family_root(family, family_dir)
        paths = sorted(
            path
            for pattern in ("*.yaml", "*.yml", "*.json")
            for path in family_dir.glob(pattern)
        )
        for path in paths:
            _validate_source_path(path, family_dir)
            payload = _load_mapping(path)
            expected_version = SCHEMA_VERSION_BY_FAMILY[family]
            actual_version = payload.get("schema_version")
            if actual_version != expected_version:
                raise ReferenceSourceError(
                    code="source_family_mismatch",
                    message="A selected reference source does not match its corpus family.",
                    detail={
                        "source_family": family,
                        "source_ref": _display_path(path),
                        "expected_schema_version": expected_version,
                        "actual_schema_version": actual_version,
                    },
                    hint="Move the record to the correct family or repair schema_version.",
                )
            records.extend(_extract_records(payload, family=family, path=path, handle_builder=make_handle))

    by_identity_lists: dict[str, list[ReferenceRecord]] = {}
    by_handle_lists: dict[str, list[ReferenceRecord]] = {}
    for record in records:
        by_identity_lists.setdefault(record.identity_key, []).append(record)
        by_handle_lists.setdefault(record.handle, []).append(record)

    return ReferenceIndex(
        records=tuple(records),
        by_identity={key: tuple(value) for key, value in by_identity_lists.items()},
        by_handle={key: tuple(value) for key, value in by_handle_lists.items()},
    )


def build_short_handle(identity_key: str, source_ref: str) -> str:
    material = f"{REFERENCE_CORPUS_PROFILE}\0{source_ref}\0{identity_key}".encode("utf-8")
    digest = hashlib.sha256(material).digest()
    encoded = base64.b32encode(digest).decode("ascii").lower().rstrip("=")
    return f"@{encoded[:8]}"


def _extract_records(
    payload: dict[str, Any],
    *,
    family: str,
    path: Path,
    handle_builder: Callable[[str, str], str],
) -> list[ReferenceRecord]:
    schema_version = str(payload["schema_version"])
    if family == "debts":
        extracted = []
        for index, item in enumerate(payload.get("items", [])):
            if isinstance(item, dict) and isinstance(item.get("id"), str):
                extracted.append(
                    _record_from_payload(
                        item,
                        entity_id=item["id"],
                        family=family,
                        schema_version=schema_version,
                        source_ref=f"{_display_path(path)}#items/{index}",
                        handle_builder=handle_builder,
                    )
                )
        return extracted

    identity_field = "decision_id" if family == "decisions" else "entity_id"
    entity_id = payload.get(identity_field)
    if not isinstance(entity_id, str):
        entity_id = payload.get("id")
    if not isinstance(entity_id, str):
        return []
    return [
        _record_from_payload(
            payload,
            entity_id=entity_id,
            family=family,
            schema_version=schema_version,
            source_ref=_display_path(path),
            handle_builder=handle_builder,
        )
    ]


def _record_from_payload(
    payload: dict[str, Any],
    *,
    entity_id: str,
    family: str,
    schema_version: str,
    source_ref: str,
    handle_builder: Callable[[str, str], str],
) -> ReferenceRecord:
    identity_key = _canonical_identity(entity_id)
    label, label_source = _extract_label(payload)
    kind = payload.get("kind")
    if not isinstance(kind, str):
        kind = DEFAULT_KIND_BY_FAMILY[family]
    status = payload.get("status", payload.get("decision_status", "unknown"))
    if not isinstance(status, str):
        status = "unknown"
    return ReferenceRecord(
        entity_id=identity_key,
        identity_key=identity_key,
        source_family=family,
        source_ref=source_ref,
        label=label,
        label_source=label_source,
        kind=kind,
        status=status,
        schema_version=schema_version,
        payload=payload,
        handle=handle_builder(identity_key, source_ref),
        source_identity_noncanonical=identity_key != entity_id,
    )


def _extract_label(payload: dict[str, Any]) -> tuple[str | None, str]:
    for field in ("label", "title", "name"):
        value = payload.get(field)
        if isinstance(value, str) and value:
            return value, field
    subject = payload.get("subject")
    if isinstance(subject, dict):
        value = subject.get("name")
        if isinstance(value, str) and value:
            return value, "subject.name"
    target = payload.get("target")
    if isinstance(target, dict):
        value = target.get("name")
        if isinstance(value, str) and value:
            return value, "target.name"
    return None, "missing"


def _resolve_one(
    *,
    input_index: int,
    value: str,
    index: ReferenceIndex,
    fields: tuple[str, ...],
    depth: int,
    item_limit: int,
) -> dict[str, object]:
    label_hint: str | None = None
    records: tuple[ReferenceRecord, ...]

    if value.startswith("@"):
        identity_records = index.by_identity.get(_canonical_identity(value), ())
        if HANDLE_RE.fullmatch(value) is None:
            if not identity_records:
                return _unresolved_result(
                    input_index,
                    "invalid_ref",
                    {"reason": "malformed_handle_or_unknown_at_identity"},
                )
            records = identity_records
            if len(records) > 1:
                return _unresolved_result(
                    input_index,
                    "ambiguous_identity",
                    {
                        "candidate_count": len(records),
                        "candidate_handles": [record.handle for record in records],
                    },
                )
        else:
            handle_records = index.by_handle.get(value, ())
            if handle_records and identity_records:
                return _unresolved_result(
                    input_index,
                    "invalid_ref",
                    {
                        "reason": "ambiguous_reference_syntax",
                        "handle_match_count": len(handle_records),
                        "identity_match_count": len(identity_records),
                    },
                )
            if handle_records:
                records = handle_records
                if len(records) > 1:
                    return _unresolved_result(
                        input_index,
                        "ambiguous_handle",
                        {"candidate_count": len(records)},
                    )
            elif identity_records:
                records = identity_records
                if len(records) > 1:
                    return _unresolved_result(
                        input_index,
                        "ambiguous_identity",
                        {
                            "candidate_count": len(records),
                            "candidate_handles": [record.handle for record in records],
                        },
                    )
            else:
                return _unresolved_result(
                    input_index,
                    "stale_handle",
                    {"handle_profile": HANDLE_PROFILE, "current_match_count": 0},
                )
    else:
        identity_text = value
        if "・" in value:
            possible_label, separator, possible_identity = value.rpartition("・")
            if separator and possible_label and possible_identity:
                label_hint = possible_label
                identity_text = possible_identity
        identity_key = _canonical_identity(identity_text)
        records = index.by_identity.get(identity_key, ())
        if not records:
            return _unresolved_result(input_index, "not_found", {"current_match_count": 0})
        if len(records) > 1:
            return _unresolved_result(
                input_index,
                "ambiguous_identity",
                {
                    "candidate_count": len(records),
                    "candidate_handles": [record.handle for record in records],
                },
            )

    record = records[0]
    projected: dict[str, object] = {}
    missing_fields: list[str] = []
    for field in fields:
        value_or_missing = _field_value(record, field)
        if value_or_missing is _MISSING:
            missing_fields.append(field)
            continue
        projected[field] = _project_value(value_or_missing, depth=depth, item_limit=item_limit)

    warnings: list[dict[str, object]] = []
    if label_hint is not None:
        if record.label_source == "missing":
            warnings.append(
                {
                    "code": "label_hint_unverified",
                    "message": "The current source has no declared label to compare; resolution followed the supplied identity.",
                    "detail": {"provided_label_hint": label_hint},
                }
            )
        elif label_hint != record.label:
            warnings.append(
                {
                    "code": "label_hint_mismatch",
                    "message": "The compact-reference label does not match the current source label; resolution followed the supplied identity.",
                    "detail": {
                        "provided_label_hint": label_hint,
                        "current_label": record.label,
                        "label_source": record.label_source,
                    },
                }
            )
    if record.source_identity_noncanonical:
        warnings.append(
            {
                "code": "source_uuid_noncanonical",
                "message": "The source UUID spelling was normalized for comparison.",
                "detail": {},
            }
        )

    return {
        "input_index": input_index,
        "resolution_status": "resolved",
        "data": projected,
        "warnings": warnings,
        "missing_fields": missing_fields,
        "detail": {"source_match_count": 1},
    }


def _unresolved_result(input_index: int, status: str, detail: dict[str, object]) -> dict[str, object]:
    return {
        "input_index": input_index,
        "resolution_status": status,
        "data": None,
        "warnings": [],
        "missing_fields": [],
        "detail": detail,
    }


def _field_value(record: ReferenceRecord, field: str) -> object:
    if field == "label" and record.label is None:
        return _MISSING
    virtual_fields: dict[str, object] = {
        "handle": record.handle,
        "label": record.label,
        "label_source": record.label_source,
        "entity_id": record.entity_id,
        "kind": record.kind,
        "status": record.status,
        "schema_version": record.schema_version,
        "source_family": record.source_family,
        "source_ref": record.source_ref,
    }
    if field in virtual_fields:
        return virtual_fields[field]
    if FIELD_RE.fullmatch(field) is None:
        return _MISSING
    cursor: object = record.payload
    for component in field.split("."):
        if not isinstance(cursor, dict) or component not in cursor:
            return _MISSING
        cursor = cursor[component]
    return cursor


def _project_value(value: object, *, depth: int, item_limit: int) -> object:
    if value is None or isinstance(value, (str, int, float, bool)):
        return _json_safe(value)
    if isinstance(value, dict):
        keys = list(value)[:item_limit]
        projected: dict[str, object] = {
            "$type": "object",
            "$item_count": len(value),
            "$truncated": (depth == 0 and bool(value)) or len(value) > item_limit,
        }
        if depth > 0:
            projected["$value"] = {
                str(key): _project_value(value[key], depth=depth - 1, item_limit=item_limit)
                for key in keys
            }
        return projected
    if isinstance(value, (list, tuple)):
        items = list(value)
        projected = {
            "$type": "array",
            "$item_count": len(items),
            "$truncated": (depth == 0 and bool(items)) or len(items) > item_limit,
        }
        if depth > 0:
            projected["$value"] = [
                _project_value(item, depth=depth - 1, item_limit=item_limit)
                for item in items[:item_limit]
            ]
        return projected
    return str(value)


def _canonical_identity(value: str) -> str:
    try:
        return str(uuid.UUID(value))
    except (ValueError, AttributeError):
        return value


def _load_mapping(path: Path) -> dict[str, Any]:
    try:
        text = path.read_text(encoding="utf-8")
        data = json.loads(text) if path.suffix == ".json" else yaml.safe_load(text)
    except (OSError, UnicodeError, json.JSONDecodeError, yaml.YAMLError) as error:
        raise ReferenceSourceError(
            code="source_load_failed",
            message="A selected repo-local reference source could not be loaded.",
            detail={"source_ref": _display_path(path), "error": str(error)},
            hint="Repair the source or remove its family from source_scope.include.",
        ) from error
    if not isinstance(data, dict):
        raise ReferenceSourceError(
            code="source_load_failed",
            message="A selected repo-local reference source did not contain a mapping.",
            detail={"source_ref": _display_path(path), "loaded_type": type(data).__name__},
            hint="Use a schema-versioned mapping as the canonical source record.",
        )
    return data


def _validate_source_path(path: Path, family_dir: Path) -> None:
    try:
        family_root = family_dir.resolve(strict=True)
        resolved = path.resolve(strict=True)
        resolved.relative_to(family_root)
    except (OSError, RuntimeError, ValueError) as error:
        raise ReferenceSourceError(
            code="source_scope_violation",
            message="A selected reference source escapes its canonical family directory.",
            detail={"source_ref": _display_path(path), "source_family_root": _display_path(family_dir)},
            hint="Use regular files inside the selected repo-local family directory.",
        ) from error
    if path.is_symlink() or not resolved.is_file():
        raise ReferenceSourceError(
            code="source_scope_violation",
            message="A selected reference source is not a canonical regular file.",
            detail={"source_ref": _display_path(path)},
            hint="Replace the indirection with a regular repo-local source file.",
        )


def _validate_default_family_root(family: str, family_dir: Path) -> None:
    try:
        if EXAMPLES_DIR.is_symlink():
            raise ValueError("repo-local examples root is a symbolic link")
        examples_root = EXAMPLES_DIR.resolve(strict=True)
        resolved_family = family_dir.resolve(strict=True)
        resolved_family.relative_to(examples_root)
    except (OSError, RuntimeError, ValueError) as error:
        raise ReferenceSourceError(
            code="source_scope_violation",
            message="A selected default reference family escapes the source checkout.",
            detail={"source_family": family, "source_ref": _display_path(family_dir)},
            hint="Use the regular examples tree inside the active source checkout.",
        ) from error


def _validate_mapping(payload: dict[str, Any], schema_path: Path) -> list[str]:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    return [
        f"{'/'.join(map(str, error.path)) or '<root>'}: {error.message}"
        for error in sorted(validator.iter_errors(payload), key=lambda item: list(item.path))
    ]


def _response_meta(
    *,
    include: tuple[str, ...] | list[str],
    indexed_entity_count: int,
) -> dict[str, object]:
    return {
        "source_scope": {"mode": "repo_local", "include": list(include)},
        "reference_corpus_profile": REFERENCE_CORPUS_PROFILE,
        "handle_profile": HANDLE_PROFILE,
        "indexed_entity_count": indexed_entity_count,
        "read_only": True,
    }


def _error_response(
    *,
    code: str,
    message: str,
    detail: dict[str, object],
    hint: str,
    include: tuple[str, ...] | list[str] = (),
    indexed_entity_count: int = 0,
) -> dict[str, object]:
    return {
        "schema_version": "continuity-reference-resolution-response/v0",
        "tool": "resolve_references",
        "ok": False,
        "data": None,
        "error": {
            "code": code,
            "message": message,
            "detail": {str(key): _json_safe(value) for key, value in detail.items()},
            "hint": hint,
        },
        "meta": _response_meta(include=include, indexed_entity_count=indexed_entity_count),
    }


def _json_safe(value: object) -> object:
    if value is None or isinstance(value, (str, int, bool)):
        return value
    if isinstance(value, float):
        return value if math.isfinite(value) else str(value)
    if isinstance(value, dict):
        return {str(key): _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    return str(value)


def _display_path(path: Path) -> str:
    try:
        resolved = path.resolve()
    except (OSError, RuntimeError):
        # Error diagnostics must remain printable even for an unresolvable
        # link. Python 3.11 reports symlink loops as RuntimeError.
        return str(path)
    try:
        return resolved.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(resolved)
