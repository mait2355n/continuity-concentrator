from __future__ import annotations

import json
import os
import re
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator


from continuity_concentrator.paths import EXAMPLES_DIR, PROJECT_ROOT, SCHEMAS_DIR


GENERATED_DIR = PROJECT_ROOT / "var" / "generated" / "continuity"

REQUEST_SCHEMA = SCHEMAS_DIR / "continuity-bundle-request-v0.schema.json"
RESPONSE_SCHEMA = SCHEMAS_DIR / "continuity-bundle-response-v0.schema.json"
BUNDLE_SCHEMA = SCHEMAS_DIR / "continuity-bundle-v0.schema.json"
MANIFEST_SCHEMA = SCHEMAS_DIR / "continuity-manifest-v0.schema.json"

SCHEMA_FAMILY_BY_VERSION = {
    "continuity-fragment/v0": "fragments",
    "continuity-node/v0": "nodes",
    "continuity-relation/v0": "relations",
    "continuity-view/v0": "views",
    "continuity-bundle/v0": "bundles",
    "continuity-manifest/v0": "manifests",
    "continuity-debt/v0": "debts",
}

EXAMPLE_DIR_BY_FAMILY = {
    "fragments": EXAMPLES_DIR / "fragments",
    "nodes": EXAMPLES_DIR / "nodes",
    "relations": EXAMPLES_DIR / "relations",
    "views": EXAMPLES_DIR / "views",
    "bundles": EXAMPLES_DIR / "bundles",
    "manifests": EXAMPLES_DIR / "manifests",
    "debts": EXAMPLES_DIR / "debts",
}

GRAPH_FAMILY_BY_BUNDLE_FIELD = {
    "node_refs": "nodes",
    "relation_refs": "relations",
    "view_refs": "views",
}

DEFAULT_DETAIL_REFS = (
    "docs/activation-decision.md",
    "docs/coherence-policy.md",
    "docs/mcp-continuity-bundle-contract.md",
    "docs/mcp-deployment.md",
    "docs/plugin-package.md",
    "docs/prototype-acceptance.md",
    "docs/prototype-brief-2026-06-25.md",
    "docs/read-elision.md",
    "docs/repo-local-usage.md",
    "examples/acceptance/prototype.acceptance-review-bundle.json",
    "examples/decisions/activation-path.pending.record.yaml",
)

HISTORICAL_SNAPSHOT_REFS = {
    "docs/prototype-brief-2026-06-25.md",
}

ESCALATION_REASON_BY_RELATION_TYPE = {
    "conflicts_with": "Selected relation has type conflicts_with.",
    "overlaps_with": "Selected relation has type overlaps_with.",
    "stale_propagates_to": "Selected relation has type stale_propagates_to.",
}

PENDING_ACTIVATION_DECISION_REF = "examples/decisions/activation-path.pending.record.yaml"
GENERATED_ARTIFACT_LIFECYCLE_REF = "docs/generated-artifact-lifecycle.md"

ACTIVATION_RELEVANCE_REFS = {
    "activation-decision.runtime-path.pending-v0",
    "decision.activation-path-pending-v0",
    "decision.repo-local-plugin-package-v0",
    "debt.registration-and-skill-deployment",
    "docs/activation-decision.md",
    "docs/mcp-deployment.md",
    "docs/plugin-package.md",
    "examples/decisions/activation-path.pending.record.yaml",
    "examples/fragments/decision.activation-path-pending-v0.yaml",
    "examples/fragments/decision.repo-local-plugin-package-v0.yaml",
}
GENERATION_RELEVANCE_REFS = {
    "decision.generated-artifact-lifecycle-v0",
    "docs/generated-artifact-lifecycle.md",
    "examples/fragments/decision.generated-artifact-lifecycle-v0.yaml",
}
ACTIVATION_RELEVANCE_TERMS = (
    "activation",
    "activate runtime",
    "global mcp",
    "plugin install",
    "runtime registration",
    "runtime path",
    "活性化",
)
GENERATION_RELEVANCE_TERMS = (
    "generate missing",
    "generate_missing",
    "generated artifact",
    "generated-artifact",
    "provisional artifact",
    "生成物",
)


@dataclass(frozen=True)
class ArtifactPair:
    bundle_ref: str | None
    manifest_ref: str | None

    @property
    def complete(self) -> bool:
        return self.bundle_ref is not None and self.manifest_ref is not None


@dataclass(frozen=True)
class TargetResolution:
    requested_ref: str
    kind: str
    family: str
    identity: str | None = None
    path_ref: str | None = None
    related_relation_refs: tuple[str, ...] = ()
    source_status: str | None = None
    source_reason: str | None = None


@dataclass(frozen=True)
class PendingArtifactPair:
    bundle_path: Path
    manifest_path: Path
    bundle_text: str
    manifest_text: str


class ContinuitySelectionError(ValueError):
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


def build_continuity_bundle_response(request: dict[str, Any]) -> dict[str, object]:
    """Return a refs-only response; generate_missing may write provisional artifacts."""
    request_errors = _validate_mapping(request, REQUEST_SCHEMA)
    if request_errors:
        return _error_response(
            code="input_schema_invalid",
            message="Request does not match continuity-bundle-request/v0.",
            detail={"errors": request_errors},
            hint="Use docs/mcp-continuity-bundle-contract.md and examples/mcp/continuity_bundle.request.yaml.",
        )

    selection_error = _validate_required_source_scope(request)
    if selection_error is not None:
        return selection_error

    try:
        include = set(request["source_scope"]["include"])
        index = _load_example_index(include)
        artifact_pair = _select_existing_artifact_pair(request, index)
        _validate_artifact_pair_availability(request, artifact_pair)
        target_resolutions = _resolve_request_targets(
            request=request,
            index=index,
            include=include,
            artifact_pair=artifact_pair,
        )
        _validate_existing_artifact_constraints(request, artifact_pair, index)
        _validate_existing_artifact_freshness(
            request,
            artifact_pair,
            index,
            target_resolutions=target_resolutions,
        )
        response, pending_pair = _build_success_response(
            request,
            index,
            artifact_pair=artifact_pair,
            target_resolutions=target_resolutions,
        )
    except SelectionTooLargeError as error:
        return _error_response(
            code="selection_exceeds_max_items",
            message="Deterministic repo-local selection exceeds constraints.max_items.",
            detail={"max_items": error.max_items, "selected_count": error.selected_count},
            hint="Increase constraints.max_items or narrow target_refs.",
        )
    except ContinuitySelectionError as error:
        return _error_response(
            code=error.code,
            message=error.message,
            detail=error.detail,
            hint=error.hint,
        )
    except ValueError as error:
        return _error_response(
            code="selection_failed",
            message="Deterministic repo-local selection could not build a bundle response.",
            detail={"error": str(error)},
            hint="Check repo-local example artifacts and source_scope.include.",
        )
    response_errors = _validate_mapping(response, RESPONSE_SCHEMA)
    if response_errors:
        return _error_response(
            code="response_generation_invalid",
            message="The generated repo-local continuity_bundle response is invalid.",
            detail={"errors": response_errors},
            hint="Fix selection logic or docs/schemas/continuity-bundle-response-v0.schema.json before using the MCP prototype.",
        )
    if pending_pair is not None:
        try:
            _write_generated_artifact_pair(
                bundle_path=pending_pair.bundle_path,
                manifest_path=pending_pair.manifest_path,
                bundle_text=pending_pair.bundle_text,
                manifest_text=pending_pair.manifest_text,
            )
        except ContinuitySelectionError as error:
            return _error_response(
                code=error.code,
                message=error.message,
                detail=error.detail,
                hint=error.hint,
            )
    return response


def _error_response(*, code: str, message: str, detail: dict[str, object], hint: str) -> dict[str, object]:
    return {
        "schema_version": "continuity-bundle-response/v0",
        "tool": "continuity_bundle",
        "ok": False,
        "error": {
            "code": code,
            "message": message,
            "detail": detail,
            "hint": hint,
        },
        "meta": {
            "source_scope": {"mode": "repo_local"},
            "generated": False,
        },
    }


def _validate_mapping(payload: dict[str, Any], schema_path: Path) -> list[str]:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    return [
        f"{'/'.join(map(str, error.path)) or '<root>'}: {error.message}"
        for error in sorted(validator.iter_errors(payload), key=lambda item: list(item.path))
    ]


def _load_yaml(path: Path) -> dict[str, Any]:
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, yaml.YAMLError) as error:
        raise ContinuitySelectionError(
            code="source_load_failed",
            message="A permitted repo-local continuity source could not be loaded.",
            detail={"source_ref": _display_path(path), "error": str(error)},
            hint="Repair the included source file or remove its family from source_scope.include.",
        ) from error
    if not isinstance(data, dict):
        raise ContinuitySelectionError(
            code="source_load_failed",
            message="A permitted repo-local continuity source did not contain a mapping.",
            detail={"source_ref": _display_path(path), "loaded_type": type(data).__name__},
            hint="Make the included YAML source a mapping that follows its declared schema.",
        )
    return data


def _load_example_index(include: set[str]) -> dict[str, Any]:
    id_index: dict[str, Path] = {}
    data_by_id: dict[str, dict[str, Any]] = {}
    family_by_id: dict[str, str] = {}
    data_by_path_ref: dict[str, dict[str, Any]] = {}
    family_by_path_ref: dict[str, str] = {}
    identity_by_path_ref: dict[str, str] = {}
    paths_by_family: dict[str, list[Path]] = {
        "fragments": [],
        "nodes": [],
        "relations": [],
        "views": [],
        "bundles": [],
        "manifests": [],
        "debts": [],
    }
    debt_status_by_id: dict[str, str] = {}
    source_declarations_by_bundle_ref: dict[str, dict[str, dict[str, str]]] = {}
    related_relation_refs_by_endpoint: dict[str, list[str]] = {}
    declared_family_by_ref: dict[str, str] = {}

    for family in sorted(include & EXAMPLE_DIR_BY_FAMILY.keys()):
        family_dir = EXAMPLE_DIR_BY_FAMILY[family]
        if EXAMPLES_DIR.is_symlink() or family_dir.is_symlink():
            raise ContinuitySelectionError(
                code="source_scope_violation",
                message="An included source family is not a canonical regular directory.",
                detail={"source_family": family, "source_ref": _display_path(family_dir)},
                hint="Use the regular examples tree inside the active source checkout.",
            )
        for path in sorted(family_dir.glob("*.yaml")):
            _validate_included_source_path(path, family_dir)
            data = _load_yaml(path)
            detected_family = SCHEMA_FAMILY_BY_VERSION.get(data.get("schema_version"))
            if detected_family != family:
                raise ContinuitySelectionError(
                    code="source_family_mismatch",
                    message="An included example file does not match its source family directory.",
                    detail={
                        "source_ref": _relative_ref(path),
                        "expected_family": family,
                        "detected_family": detected_family,
                    },
                    hint="Move the file to its matching family directory or correct schema_version.",
                )

            path_ref = _relative_ref(path)
            paths_by_family[family].append(path)
            data_by_path_ref[path_ref] = data
            family_by_path_ref[path_ref] = family

            artifact_id = data.get("id")
            if isinstance(artifact_id, str):
                _add_index_identity(
                    artifact_id=artifact_id,
                    path=path,
                    data=data,
                    family=family,
                    id_index=id_index,
                    data_by_id=data_by_id,
                    family_by_id=family_by_id,
                )
                identity_by_path_ref[path_ref] = artifact_id

            if family == "debts":
                for item in data.get("items", []):
                    debt_id = item.get("id")
                    if isinstance(debt_id, str):
                        _add_index_identity(
                            artifact_id=debt_id,
                            path=path,
                            data=item,
                            family="debts",
                            id_index=id_index,
                            data_by_id=data_by_id,
                            family_by_id=family_by_id,
                        )
                        debt_status_by_id[debt_id] = str(item.get("status", ""))

            if family == "relations" and isinstance(artifact_id, str):
                for endpoint in (data.get("source"), data.get("target")):
                    if not isinstance(endpoint, str):
                        continue
                    related = related_relation_refs_by_endpoint.setdefault(endpoint, [])
                    _append_unique(related, artifact_id)

            if family == "bundles":
                declarations: dict[str, dict[str, str]] = {}
                for item in data.get("sources", {}).get("consulted", []):
                    source_id = item.get("id")
                    source_ref = item.get("ref")
                    if not isinstance(source_id, str) or not isinstance(source_ref, str):
                        continue
                    if source_id in declarations:
                        raise ContinuitySelectionError(
                            code="source_identity_conflict",
                            message="A selected bundle declares one source identity more than once.",
                            detail={"bundle_ref": path_ref, "identity": source_id},
                            hint="Keep one canonical source declaration for each consulted identity.",
                        )
                    declarations[source_id] = {
                        "id": source_id,
                        "ref": source_ref,
                        "status": str(item.get("status", "draft")),
                        "reason": str(item.get("reason", "Declared by the selected task bundle.")),
                    }
                    source_family = _source_family_for_ref(source_ref)
                    if source_family is not None:
                        _record_declared_family(
                            declared_family_by_ref,
                            identity=source_id,
                            family=source_family,
                            source_ref=path_ref,
                        )
                source_declarations_by_bundle_ref[path_ref] = declarations
                for field, declared_family in GRAPH_FAMILY_BY_BUNDLE_FIELD.items():
                    for declared_ref in data.get(field, []):
                        if isinstance(declared_ref, str):
                            _record_declared_family(
                                declared_family_by_ref,
                                identity=declared_ref,
                                family=declared_family,
                                source_ref=path_ref,
                            )

            if family == "manifests":
                for field, declared_family in {
                    "nodes": "nodes",
                    "relations": "relations",
                    "views": "views",
                }.items():
                    for declared_ref in data.get(field, []):
                        if isinstance(declared_ref, str):
                            _record_declared_family(
                                declared_family_by_ref,
                                identity=declared_ref,
                                family=declared_family,
                                source_ref=path_ref,
                            )

    return {
        "id_index": id_index,
        "data_by_id": data_by_id,
        "family_by_id": family_by_id,
        "data_by_path_ref": data_by_path_ref,
        "family_by_path_ref": family_by_path_ref,
        "identity_by_path_ref": identity_by_path_ref,
        "paths_by_family": paths_by_family,
        "debt_status_by_id": debt_status_by_id,
        "source_declarations_by_bundle_ref": source_declarations_by_bundle_ref,
        "related_relation_refs_by_endpoint": related_relation_refs_by_endpoint,
        "declared_family_by_ref": declared_family_by_ref,
    }


def _add_index_identity(
    *,
    artifact_id: str,
    path: Path,
    data: dict[str, Any],
    family: str,
    id_index: dict[str, Path],
    data_by_id: dict[str, dict[str, Any]],
    family_by_id: dict[str, str],
) -> None:
    existing_path = id_index.get(artifact_id)
    if existing_path is not None:
        raise ContinuitySelectionError(
            code="source_identity_conflict",
            message="Two permitted repo-local sources declare the same identity.",
            detail={
                "identity": artifact_id,
                "source_refs": [_relative_ref(existing_path), _relative_ref(path)],
            },
            hint="Give each continuity entity one canonical id before selecting it.",
        )
    id_index[artifact_id] = path
    data_by_id[artifact_id] = data
    family_by_id[artifact_id] = family


def _record_declared_family(
    declared_families: dict[str, str],
    *,
    identity: str,
    family: str,
    source_ref: str,
) -> None:
    existing_family = declared_families.get(identity)
    if existing_family is not None and existing_family != family:
        raise ContinuitySelectionError(
            code="source_identity_conflict",
            message="Repo-local artifacts assign one identity to different source families.",
            detail={
                "identity": identity,
                "existing_family": existing_family,
                "conflicting_family": family,
                "source_ref": source_ref,
            },
            hint="Keep entity identity and source family stable across task artifacts.",
        )
    declared_families[identity] = family


def _validate_required_source_scope(request: dict[str, Any]) -> dict[str, object] | None:
    include = set(request["source_scope"]["include"])
    missing_required_families = sorted({"bundles", "manifests"} - include)
    if missing_required_families:
        return _error_response(
            code="source_scope_insufficient",
            message="source_scope.include does not permit the artifact families required for a bundle response.",
            detail={"missing_required_families": missing_required_families},
            hint="Include at least bundles and manifests for continuity-bundle-response/v0.",
        )
    return None


def _select_existing_artifact_pair(request: dict[str, Any], index: dict[str, Any]) -> ArtifactPair:
    task_id = request["task"]["id"]
    task_summary = request["task"]["summary"]

    exact_bundle_refs: list[str] = []
    id_only_bundle_refs: list[str] = []
    for path in index["paths_by_family"]["bundles"]:
        path_ref = _relative_ref(path)
        bundle = index["data_by_path_ref"][path_ref]
        bundle_task = bundle.get("task", {})
        if bundle_task.get("id") != task_id:
            continue
        id_only_bundle_refs.append(path_ref)
        if bundle_task.get("summary") == task_summary:
            exact_bundle_refs.append(path_ref)

    manifest_refs = [
        _relative_ref(path)
        for path in index["paths_by_family"]["manifests"]
        if index["data_by_path_ref"][_relative_ref(path)].get("task") == task_summary
    ]

    if len(exact_bundle_refs) > 1 or len(manifest_refs) > 1:
        raise ContinuitySelectionError(
            code="task_artifact_pair_ambiguous",
            message="More than one repo-local task artifact matches the requested identity.",
            detail={
                "task_id": task_id,
                "task_summary": task_summary,
                "bundle_refs": exact_bundle_refs,
                "manifest_refs": manifest_refs,
            },
            hint="Keep one canonical bundle and one canonical manifest for a task identity.",
        )

    if id_only_bundle_refs and not exact_bundle_refs:
        raise ContinuitySelectionError(
            code="task_artifact_identity_mismatch",
            message="A repo-local bundle matches task.id but not task.summary.",
            detail={
                "task_id": task_id,
                "task_summary": task_summary,
                "id_matching_bundle_refs": id_only_bundle_refs,
            },
            hint="Use the task summary recorded by the bundle or deliberately create a new task identity.",
        )

    bundle_ref = exact_bundle_refs[0] if exact_bundle_refs else None
    manifest_ref = manifest_refs[0] if manifest_refs else None
    if (bundle_ref is None) != (manifest_ref is None):
        raise ContinuitySelectionError(
            code="task_artifact_pair_incomplete",
            message="Only one member of the repo-local bundle and manifest pair exists.",
            detail={
                "task_id": task_id,
                "task_summary": task_summary,
                "bundle_ref": bundle_ref,
                "manifest_ref": manifest_ref,
            },
            hint="Repair the task artifact pair before selecting it or generating a replacement.",
        )
    return ArtifactPair(bundle_ref=bundle_ref, manifest_ref=manifest_ref)


def _validate_artifact_pair_availability(request: dict[str, Any], pair: ArtifactPair) -> None:
    if pair.complete:
        return
    if request["output"].get("artifact_mode", "existing_only") == "generate_missing":
        return
    raise ContinuitySelectionError(
        code="task_artifact_not_found",
        message="No repo-local bundle and manifest pair matches the requested task identity.",
        detail={
            "task_id": request["task"]["id"],
            "task_summary": request["task"]["summary"],
        },
        hint="Use an existing task identity or set output.artifact_mode to generate_missing.",
    )


def _validate_existing_artifact_constraints(
    request: dict[str, Any],
    pair: ArtifactPair,
    index: dict[str, Any],
) -> None:
    if not pair.complete:
        return
    constraints = request.get("constraints", {})
    violations: list[dict[str, str]] = []
    for artifact_ref in (pair.bundle_ref, pair.manifest_ref):
        if artifact_ref is None:
            continue
        artifact = index["data_by_path_ref"][artifact_ref]
        if constraints.get("include_inferred", True) is False and artifact.get("inferred"):
            violations.append(
                {"artifact_ref": artifact_ref, "constraint": "include_inferred", "field": "inferred"}
            )
        if constraints.get("include_stale_candidates", True) is False and artifact.get("stale_candidates"):
            violations.append(
                {
                    "artifact_ref": artifact_ref,
                    "constraint": "include_stale_candidates",
                    "field": "stale_candidates",
                }
            )
        if artifact.get("schema_version") == "continuity-bundle/v0":
            for item in artifact.get("sources", {}).get("consulted", []):
                status = str(item.get("status", ""))
                if constraints.get("include_inferred", True) is False and status == "inferred":
                    violations.append(
                        {
                            "artifact_ref": artifact_ref,
                            "constraint": "include_inferred",
                            "field": "sources.consulted.status",
                        }
                    )
                if (
                    constraints.get("include_stale_candidates", True) is False
                    and status in {"stale", "superseded"}
                ):
                    violations.append(
                        {
                            "artifact_ref": artifact_ref,
                            "constraint": "include_stale_candidates",
                            "field": "sources.consulted.status",
                        }
                    )
        for field, identity in _artifact_identity_refs(artifact):
            entity = index["data_by_id"].get(identity)
            if not isinstance(entity, dict):
                continue
            violation = _status_constraint_violation(entity, constraints)
            if violation is not None:
                violations.append(
                    {
                        "artifact_ref": artifact_ref,
                        "constraint": violation,
                        "field": f"{field}.entity_status",
                        "entity_ref": identity,
                    }
                )
        if (
            constraints.get("include_debt", True) is False
            and artifact.get("schema_version") == "continuity-manifest/v0"
            and artifact.get("debt")
        ):
            violations.append({"artifact_ref": artifact_ref, "constraint": "include_debt", "field": "debt"})
    if violations:
        raise ContinuitySelectionError(
            code="artifact_constraints_unsatisfied",
            message="The existing task artifacts contain material excluded by request constraints.",
            detail={"violations": violations},
            hint="Allow the recorded uncertainty or use a separately reviewed artifact projection; v0 does not hide it.",
        )


def _validate_existing_artifact_freshness(
    request: dict[str, Any],
    pair: ArtifactPair,
    index: dict[str, Any],
    *,
    target_resolutions: list[TargetResolution],
) -> None:
    if not pair.complete:
        return
    assert pair.bundle_ref is not None
    assert pair.manifest_ref is not None

    bundle = index["data_by_path_ref"][pair.bundle_ref]
    marker_value = bundle.get("generated_at")
    try:
        if not isinstance(marker_value, str):
            raise ValueError("generated_at is not a string")
        normalized_marker = marker_value[:-1] + "+00:00" if marker_value.endswith("Z") else marker_value
        marker = datetime.fromisoformat(normalized_marker)
        if marker.tzinfo is None:
            raise ValueError("generated_at has no timezone offset")
    except ValueError as error:
        _raise_artifact_freshness_error(
            [
                {
                    "artifact_ref": pair.bundle_ref,
                    "constraint": "freshness_current_state",
                    "field": "generated_at",
                    "reason": f"The current-authority marker is missing or invalid: {error}",
                }
            ]
        )

    include = set(request["source_scope"]["include"])
    marker_utc = marker.astimezone(timezone.utc)
    violations: list[dict[str, str]] = []
    for source_ref in _artifact_freshness_dependency_refs(pair, index, target_resolutions):
        if source_ref in HISTORICAL_SNAPSHOT_REFS:
            continue
        family = _source_family_for_ref(source_ref)
        if family is None or family not in include:
            continue
        try:
            canonical_ref = _validated_repo_file_ref(source_ref)
            source_mtime = datetime.fromtimestamp(
                (PROJECT_ROOT / canonical_ref).stat().st_mtime,
                tz=timezone.utc,
            )
        except (ContinuitySelectionError, OSError) as error:
            violations.append(
                {
                    "artifact_ref": pair.bundle_ref,
                    "constraint": "freshness_current_state",
                    "field": "sources",
                    "source_ref": source_ref,
                    "reason": f"A declared freshness dependency could not be inspected: {error}",
                }
            )
            continue
        if source_mtime > marker_utc:
            violations.append(
                {
                    "artifact_ref": pair.bundle_ref,
                    "constraint": "freshness_current_state",
                    "field": "sources",
                    "source_ref": canonical_ref,
                    "source_mtime": source_mtime.isoformat(timespec="seconds"),
                    "checked_at": marker.isoformat(),
                    "reason": "The permitted source changed after the current-authority bundle marker.",
                }
            )
    if violations:
        _raise_artifact_freshness_error(violations)


def _artifact_freshness_dependency_refs(
    pair: ArtifactPair,
    index: dict[str, Any],
    target_resolutions: list[TargetResolution],
) -> list[str]:
    assert pair.bundle_ref is not None
    assert pair.manifest_ref is not None
    bundle = index["data_by_path_ref"][pair.bundle_ref]
    manifest = index["data_by_path_ref"][pair.manifest_ref]
    refs: list[str] = []

    for source_ref in DEFAULT_DETAIL_REFS:
        _append_unique(refs, source_ref)
    for item in bundle.get("sources", {}).get("consulted", []):
        source_ref = item.get("ref")
        if isinstance(source_ref, str):
            _append_unique(refs, source_ref)
    for artifact in (bundle, manifest):
        for _, identity in _artifact_identity_refs(artifact):
            path = index["id_index"].get(identity)
            if path is not None:
                _append_unique(refs, _relative_ref(path))
    for detail_ref in bundle.get("handoff", {}).get("detail_refs", []):
        if isinstance(detail_ref, str):
            _append_unique(refs, detail_ref)
    for detail_ref in manifest.get("context", {}).get("detail_refs", []):
        if isinstance(detail_ref, str):
            _append_unique(refs, detail_ref)
    for resolution in target_resolutions:
        if resolution.path_ref is not None:
            _append_unique(refs, resolution.path_ref)
        if resolution.identity is not None:
            path = index["id_index"].get(resolution.identity)
            if path is not None:
                _append_unique(refs, _relative_ref(path))

    return [ref for ref in refs if ref not in {pair.bundle_ref, pair.manifest_ref}]


def _raise_artifact_freshness_error(violations: list[dict[str, str]]) -> None:
    raise ContinuitySelectionError(
        code="artifact_constraints_unsatisfied",
        message="The existing task artifacts cannot support a current-state response.",
        detail={"violations": violations},
        hint="Review the changed permitted sources and refresh the current-authority bundle marker before retrying.",
    )


def _artifact_identity_refs(artifact: dict[str, Any]) -> list[tuple[str, str]]:
    schema_version = artifact.get("schema_version")
    fields: tuple[str, ...]
    if schema_version == "continuity-bundle/v0":
        fields = ("node_refs", "relation_refs", "view_refs")
    elif schema_version == "continuity-manifest/v0":
        fields = ("consulted", "nodes", "relations", "views")
    else:
        return []

    refs: list[tuple[str, str]] = []
    for field in fields:
        for identity in artifact.get(field, []):
            if isinstance(identity, str):
                refs.append((field, identity))
    if schema_version == "continuity-bundle/v0":
        for item in artifact.get("sources", {}).get("consulted", []):
            identity = item.get("id")
            if isinstance(identity, str):
                refs.append(("sources.consulted", identity))
    return refs


def _resolve_request_targets(
    *,
    request: dict[str, Any],
    index: dict[str, Any],
    include: set[str],
    artifact_pair: ArtifactPair,
) -> list[TargetResolution]:
    target_refs = [str(target_ref) for target_ref in request.get("target_refs", [])]
    if not target_refs:
        target_refs = _default_target_refs(index, include)

    task_source_declarations: dict[str, dict[str, str]] = {}
    task_declared_families: dict[str, str] = {}
    if artifact_pair.bundle_ref is not None:
        task_source_declarations = index["source_declarations_by_bundle_ref"].get(
            artifact_pair.bundle_ref, {}
        )
        bundle = index["data_by_path_ref"][artifact_pair.bundle_ref]
        for field, family in GRAPH_FAMILY_BY_BUNDLE_FIELD.items():
            for declared_ref in bundle.get(field, []):
                if isinstance(declared_ref, str):
                    task_declared_families[declared_ref] = family
        for source_id, declaration in task_source_declarations.items():
            family = _source_family_for_ref(declaration["ref"])
            if family is not None:
                task_declared_families[source_id] = family

    resolutions = [
        _resolve_target_ref(
            target_ref,
            index=index,
            include=include,
            task_source_declarations=task_source_declarations,
            task_declared_families=task_declared_families,
        )
        for target_ref in target_refs
    ]
    for resolution in resolutions:
        _validate_resolution_constraints(resolution, request, index)
    return resolutions


def _resolve_target_ref(
    target_ref: str,
    *,
    index: dict[str, Any],
    include: set[str],
    task_source_declarations: dict[str, dict[str, str]],
    task_declared_families: dict[str, str],
) -> TargetResolution:
    family = index["family_by_id"].get(target_ref)
    if family is not None:
        path = index["id_index"][target_ref]
        data = index["data_by_id"][target_ref]
        return TargetResolution(
            requested_ref=target_ref,
            kind="entity",
            family=family,
            identity=target_ref,
            path_ref=_relative_ref(path),
            source_status=str(data.get("status", "active")),
            source_reason=_consulted_reason(data),
        )

    declaration = task_source_declarations.get(target_ref)
    if declaration is not None:
        path_ref = _normalized_repo_path_ref(declaration["ref"])
        family = _source_family_for_ref(path_ref)
        if family is None:
            raise ContinuitySelectionError(
                code="unsupported_target_kind",
                message="The selected task bundle declares a target outside the v0 source families.",
                detail={"target_ref": target_ref, "resolved_ref": path_ref},
                hint="Use a node, relation, view, fragment, debt, bundle, manifest, or document target in v0.",
            )
        _require_family_in_scope(target_ref, family, include)
        path_ref = _validated_repo_file_ref(path_ref)
        _require_canonical_path_family(target_ref, family, path_ref)
        return TargetResolution(
            requested_ref=target_ref,
            kind="declared_source",
            family=family,
            identity=target_ref,
            path_ref=path_ref,
            source_status=declaration["status"],
            source_reason=declaration["reason"],
        )

    if _looks_like_repo_path_ref(target_ref):
        path_ref = _normalized_repo_path_ref(target_ref)
        family = _source_family_for_ref(path_ref)
        if family is None:
            raise ContinuitySelectionError(
                code="unsupported_target_kind",
                message="The repo-local path does not belong to a v0 continuity source family.",
                detail={"target_ref": target_ref, "resolved_ref": path_ref},
                hint="Use README.md, docs/, or a supported continuity family under examples/.",
            )
        _require_family_in_scope(target_ref, family, include)
        path_ref = _validated_repo_file_ref(path_ref)
        _require_canonical_path_family(target_ref, family, path_ref)
        identity = index["identity_by_path_ref"].get(path_ref)
        data = index["data_by_path_ref"].get(path_ref, {})
        return TargetResolution(
            requested_ref=target_ref,
            kind="path",
            family=family,
            identity=identity,
            path_ref=path_ref,
            source_status=str(data.get("status", "draft")),
            source_reason=_consulted_reason(data) if data else "Explicit repo-local path supplied by the caller.",
        )

    declared_family = task_declared_families.get(target_ref) or index["declared_family_by_ref"].get(target_ref)
    if declared_family is not None:
        _require_family_in_scope(target_ref, declared_family, include)
        raise ContinuitySelectionError(
            code="unknown_target_ref",
            message="A repo-local artifact declares the target identity, but its canonical source is unavailable.",
            detail={"unknown_target_refs": [target_ref], "declared_family": declared_family},
            hint="Repair the canonical source file for the declared identity.",
        )

    related_relation_refs = index["related_relation_refs_by_endpoint"].get(target_ref, [])
    if related_relation_refs:
        _require_family_in_scope(target_ref, "relations", include)
        return TargetResolution(
            requested_ref=target_ref,
            kind="declared_external",
            family="relations",
            identity=target_ref,
            related_relation_refs=tuple(related_relation_refs),
        )

    raise ContinuitySelectionError(
        code="unknown_target_ref",
        message="Request contains a target_ref without an exact repo-local identity declaration.",
        detail={"unknown_target_refs": [target_ref]},
        hint="Use an exact entity id, safe repo-local path, selected-bundle source id, or declared relation endpoint.",
    )


def _require_family_in_scope(target_ref: str, family: str, include: set[str]) -> None:
    if family in include:
        return
    raise ContinuitySelectionError(
        code="target_ref_excluded_by_source_scope",
        message="A target_ref belongs to a source family excluded by source_scope.include.",
        detail={"excluded_target_refs": [target_ref], "required_family": family},
        hint="Include the target source family or remove that target_ref.",
    )


def _require_canonical_path_family(target_ref: str, expected_family: str, canonical_ref: str) -> None:
    canonical_family = _source_family_for_ref(canonical_ref)
    if canonical_family == expected_family:
        return
    raise ContinuitySelectionError(
        code="invalid_target_ref",
        message="A repo-local path crosses source-family identity through indirection.",
        detail={
            "target_ref": target_ref,
            "expected_family": expected_family,
            "canonical_ref": canonical_ref,
            "canonical_family": canonical_family,
        },
        hint="Use the canonical file path from its actual permitted source family.",
    )


def _validate_resolution_constraints(
    resolution: TargetResolution,
    request: dict[str, Any],
    index: dict[str, Any],
) -> None:
    constraints = request.get("constraints", {})
    if resolution.family == "debts" and constraints.get("include_debt", True) is False:
        _raise_target_constraint_error(resolution, "include_debt")
    if resolution.kind == "declared_external":
        _validate_external_resolution_constraints(resolution, constraints, index)
        return
    if resolution.identity is None:
        return
    data = index["data_by_id"].get(resolution.identity, {})
    violation = _status_constraint_violation(data, constraints, fallback_status=resolution.source_status)
    if violation is not None:
        _raise_target_constraint_error(resolution, violation)


def _validate_external_resolution_constraints(
    resolution: TargetResolution,
    constraints: dict[str, Any],
    index: dict[str, Any],
) -> None:
    violations = [
        _status_constraint_violation(index["data_by_id"].get(ref, {}), constraints)
        for ref in resolution.related_relation_refs
    ]
    if violations and all(violation is not None for violation in violations):
        unique_violations = {str(violation) for violation in violations}
        constraint = next(iter(unique_violations)) if len(unique_violations) == 1 else "multiple_status_flags"
        _raise_target_constraint_error(resolution, constraint)


def _status_constraint_violation(
    data: dict[str, Any],
    constraints: dict[str, Any],
    *,
    fallback_status: str | None = None,
) -> str | None:
    status = str(data.get("status", fallback_status or ""))
    if status == "inferred" and constraints.get("include_inferred", True) is False:
        return "include_inferred"
    if status in {"stale", "superseded"} and constraints.get("include_stale_candidates", True) is False:
        return "include_stale_candidates"
    return None


def _entity_status_allowed(
    data: dict[str, Any],
    include_inferred: bool,
    include_stale_candidates: bool,
) -> bool:
    return (
        _status_constraint_violation(
            data,
            {
                "include_inferred": include_inferred,
                "include_stale_candidates": include_stale_candidates,
            },
        )
        is None
    )


def _raise_target_constraint_error(resolution: TargetResolution, constraint: str) -> None:
    raise ContinuitySelectionError(
        code="target_ref_excluded_by_constraints",
        message="An explicit target_ref is excluded by request constraints.",
        detail={"target_ref": resolution.requested_ref, "constraint": constraint},
        hint="Allow the target material or remove that target_ref; v0 does not silently omit explicit targets.",
    )


def _build_success_response(
    request: dict[str, Any],
    index: dict[str, Any],
    *,
    artifact_pair: ArtifactPair,
    target_resolutions: list[TargetResolution],
) -> tuple[dict[str, object], PendingArtifactPair | None]:
    data, pending_pair = _select_response_data(
        request,
        index,
        artifact_pair=artifact_pair,
        target_resolutions=target_resolutions,
    )
    return (
        {
            "schema_version": "continuity-bundle-response/v0",
            "tool": "continuity_bundle",
            "ok": True,
            "data": data,
            "error": None,
            "meta": {
                "source_scope": {"mode": "repo_local"},
                "generated": True,
            },
        },
        pending_pair,
    )


def _select_response_data(
    request: dict[str, Any],
    index: dict[str, Any],
    *,
    artifact_pair: ArtifactPair,
    target_resolutions: list[TargetResolution],
) -> tuple[dict[str, object], PendingArtifactPair | None]:
    include = set(request["source_scope"]["include"])
    constraints = request.get("constraints", {})
    include_inferred = constraints.get("include_inferred", True)
    include_stale_candidates = constraints.get("include_stale_candidates", True)
    include_debt = constraints.get("include_debt", True)

    node_refs: list[str] = []
    relation_refs: list[str] = []
    view_refs: list[str] = []
    debt_refs: list[str] = []
    detail_refs: list[str] = []

    for detail_ref in DEFAULT_DETAIL_REFS:
        _append_scoped_detail_ref(detail_refs, detail_ref, include)

    for resolution in target_resolutions:
        _apply_target_resolution(
            resolution=resolution,
            node_refs=node_refs,
            relation_refs=relation_refs,
            view_refs=view_refs,
            debt_refs=debt_refs,
            detail_refs=detail_refs,
            index=index,
            include=include,
            include_inferred=include_inferred,
            include_stale_candidates=include_stale_candidates,
            include_debt=include_debt,
        )

    selected_before_relation_expansion = list(node_refs)
    for node_ref in selected_before_relation_expansion:
        node = index["data_by_id"].get(node_ref, {})
        for relation_ref in node.get("relation_refs", []):
            _add_relation(
                str(relation_ref),
                relation_refs,
                node_refs,
                index,
                include,
                include_inferred,
                include_stale_candidates,
            )
        if include_debt and "debts" in include:
            for debt_ref in node.get("debt_refs", []):
                _add_debt(str(debt_ref), debt_refs, index)
        for detail_ref in node.get("detail_refs", []):
            _append_scoped_detail_ref(detail_refs, str(detail_ref), include)

    if not include_debt:
        debt_refs.clear()

    task_relevance = _task_relevance(
        request=request,
        target_resolutions=target_resolutions,
        relation_refs=relation_refs,
        debt_refs=debt_refs,
        index=index,
    )
    _append_task_local_detail_refs(detail_refs, task_relevance, include)

    _enforce_max_items(request, node_refs, relation_refs, view_refs)

    if not artifact_pair.complete and not target_resolutions:
        raise ContinuitySelectionError(
            code="no_selectable_continuity_material",
            message="generate_missing has no task artifact or selectable target material to concentrate.",
            detail={"task_id": request["task"]["id"]},
            hint="Supply target_refs from an included repo-local continuity family.",
        )
    if not artifact_pair.complete:
        unwitnessed_before_write = [
            resolution.requested_ref
            for resolution in target_resolutions
            if not _resolution_has_witness(
                resolution,
                bundle_ref="",
                manifest_ref="",
                node_refs=node_refs,
                relation_refs=relation_refs,
                view_refs=view_refs,
                debt_refs=debt_refs,
                detail_refs=detail_refs,
            )
        ]
        if unwitnessed_before_write:
            raise ContinuitySelectionError(
                code="target_ref_not_selected",
                message="One or more target_refs resolved but did not contribute selectable material.",
                detail={"unwitnessed_target_refs": unwitnessed_before_write},
                hint="Use target refs that can be represented before generate_missing writes provisional artifacts.",
            )

    bundle_ref, manifest_ref, pending_pair = _select_or_generate_artifact_refs(
        request=request,
        index=index,
        artifact_pair=artifact_pair,
        node_refs=node_refs,
        relation_refs=relation_refs,
        view_refs=view_refs,
        debt_refs=debt_refs if include_debt and "debts" in include else [],
        detail_refs=detail_refs,
        target_resolutions=target_resolutions,
        task_relevance=task_relevance,
    )
    _append_unique(detail_refs, bundle_ref)
    _append_unique(detail_refs, manifest_ref)

    unwitnessed_targets = [
        resolution.requested_ref
        for resolution in target_resolutions
        if not _resolution_has_witness(
            resolution,
            bundle_ref=bundle_ref,
            manifest_ref=manifest_ref,
            node_refs=node_refs,
            relation_refs=relation_refs,
            view_refs=view_refs,
            debt_refs=debt_refs,
            detail_refs=detail_refs,
        )
    ]
    if unwitnessed_targets:
        raise ContinuitySelectionError(
            code="target_ref_not_selected",
            message="One or more target_refs resolved but did not contribute to the response.",
            detail={"unwitnessed_target_refs": unwitnessed_targets},
            hint="Allow the target material or use target refs that can be represented by the v0 refs-only response.",
        )

    return (
        {
            "bundle_ref": bundle_ref,
            "manifest_ref": manifest_ref,
            "node_refs": node_refs if "nodes" in include else [],
            "relation_refs": relation_refs if "relations" in include else [],
            "view_refs": view_refs if "views" in include else [],
            "debt_refs": debt_refs if include_debt and "debts" in include else [],
            "detail_refs": detail_refs,
            "read_elision": _read_elision_policy(
                relation_refs=relation_refs if "relations" in include else [],
                debt_refs=debt_refs if include_debt and "debts" in include else [],
                detail_refs=detail_refs,
                index=index,
                include=include,
                bundle_ref=bundle_ref,
                manifest_ref=manifest_ref,
                task_relevance=task_relevance,
            ),
        },
        pending_pair,
    )


def _apply_target_resolution(
    *,
    resolution: TargetResolution,
    node_refs: list[str],
    relation_refs: list[str],
    view_refs: list[str],
    debt_refs: list[str],
    detail_refs: list[str],
    index: dict[str, Any],
    include: set[str],
    include_inferred: bool,
    include_stale_candidates: bool,
    include_debt: bool,
) -> None:
    if resolution.kind in {"path", "declared_source"} and resolution.path_ref is not None:
        _append_scoped_detail_ref(detail_refs, resolution.path_ref, include)

    identity = resolution.identity
    if resolution.kind == "declared_external":
        for relation_ref in resolution.related_relation_refs:
            _add_relation(
                relation_ref,
                relation_refs,
                node_refs,
                index,
                include,
                include_inferred,
                include_stale_candidates,
            )
        return
    if identity is None:
        return
    if resolution.family == "nodes":
        _add_node_with_ancestors(
            identity,
            node_refs,
            index,
            include,
            include_inferred,
            include_stale_candidates,
        )
    elif resolution.family == "relations":
        _add_relation(
            identity,
            relation_refs,
            node_refs,
            index,
            include,
            include_inferred,
            include_stale_candidates,
        )
    elif resolution.family == "views":
        _add_view(
            identity,
            view_refs,
            node_refs,
            relation_refs,
            debt_refs,
            detail_refs,
            index,
            include,
            include_inferred,
            include_stale_candidates,
        )
    elif resolution.family == "debts" and include_debt:
        _add_debt(identity, debt_refs, index)
    elif resolution.family in {"fragments", "docs"} and resolution.path_ref is not None:
        _append_scoped_detail_ref(detail_refs, resolution.path_ref, include)


def _resolution_has_witness(
    resolution: TargetResolution,
    *,
    bundle_ref: str,
    manifest_ref: str,
    node_refs: list[str],
    relation_refs: list[str],
    view_refs: list[str],
    debt_refs: list[str],
    detail_refs: list[str],
) -> bool:
    if resolution.family == "bundles":
        return resolution.path_ref == bundle_ref
    if resolution.family == "manifests":
        return resolution.path_ref == manifest_ref
    if resolution.kind in {"path", "declared_source"}:
        return resolution.path_ref in detail_refs
    if resolution.kind == "declared_external":
        return any(ref in relation_refs for ref in resolution.related_relation_refs)
    if resolution.family == "nodes":
        return resolution.identity in node_refs
    if resolution.family == "relations":
        return resolution.identity in relation_refs
    if resolution.family == "views":
        return resolution.identity in view_refs
    if resolution.family == "debts":
        return resolution.identity in debt_refs
    if resolution.family in {"fragments", "docs"}:
        return resolution.path_ref in detail_refs
    return False


def _default_target_refs(index: dict[str, Any], include: set[str]) -> list[str]:
    if "views" in include:
        view_paths = index["paths_by_family"]["views"]
        if view_paths:
            view = index["data_by_path_ref"][_relative_ref(view_paths[0])]
            view_id = view.get("id")
            if isinstance(view_id, str):
                return [view_id]
    if "nodes" in include:
        node_paths = index["paths_by_family"]["nodes"]
        if node_paths:
            node = index["data_by_path_ref"][_relative_ref(node_paths[0])]
            node_id = node.get("id")
            if isinstance(node_id, str):
                return [node_id]
    return []


def _add_node_with_ancestors(
    node_ref: str,
    node_refs: list[str],
    index: dict[str, Any],
    include: set[str],
    include_inferred: bool,
    include_stale_candidates: bool,
) -> None:
    if "nodes" not in include:
        return
    chain: list[str] = []
    position_by_ref: dict[str, int] = {}
    cursor = node_ref
    while cursor:
        if cursor in position_by_ref:
            cycle_start = position_by_ref[cursor]
            raise ContinuitySelectionError(
                code="graph_cycle_detected",
                message="A node parent chain contains a cycle.",
                detail={"cycle_refs": chain[cycle_start:] + [cursor]},
                hint="Break the parent cycle before using the affected continuity graph.",
            )
        node = index["data_by_id"].get(cursor)
        if not isinstance(node, dict) or index["family_by_id"].get(cursor) != "nodes":
            break
        position_by_ref[cursor] = len(chain)
        chain.append(cursor)
        parent = node.get("parent")
        cursor = parent if isinstance(parent, str) else ""
    for ancestor_or_node in reversed(chain):
        node = index["data_by_id"][ancestor_or_node]
        if _entity_status_allowed(node, include_inferred, include_stale_candidates):
            _append_unique(node_refs, ancestor_or_node)


def _add_relation(
    relation_ref: str,
    relation_refs: list[str],
    node_refs: list[str],
    index: dict[str, Any],
    include: set[str],
    include_inferred: bool,
    include_stale_candidates: bool,
) -> None:
    if "relations" not in include or index["family_by_id"].get(relation_ref) != "relations":
        return
    relation = index["data_by_id"][relation_ref]
    if not _entity_status_allowed(relation, include_inferred, include_stale_candidates):
        return
    for endpoint in (relation.get("source"), relation.get("target")):
        if not isinstance(endpoint, str) or index["family_by_id"].get(endpoint) != "nodes":
            continue
        endpoint_node = index["data_by_id"][endpoint]
        if not _entity_status_allowed(endpoint_node, include_inferred, include_stale_candidates):
            return
    _append_unique(relation_refs, relation_ref)
    for endpoint in (relation.get("source"), relation.get("target")):
        if isinstance(endpoint, str) and index["family_by_id"].get(endpoint) == "nodes":
            _add_node_with_ancestors(
                endpoint,
                node_refs,
                index,
                include,
                include_inferred,
                include_stale_candidates,
            )


def _add_view(
    view_ref: str,
    view_refs: list[str],
    node_refs: list[str],
    relation_refs: list[str],
    debt_refs: list[str],
    detail_refs: list[str],
    index: dict[str, Any],
    include: set[str],
    include_inferred: bool,
    include_stale_candidates: bool,
) -> None:
    if "views" not in include or index["family_by_id"].get(view_ref) != "views":
        return
    view = index["data_by_id"][view_ref]
    if not _entity_status_allowed(view, include_inferred, include_stale_candidates):
        return
    _append_unique(view_refs, view_ref)
    for node_ref in view.get("node_refs", []):
        _add_node_with_ancestors(
            str(node_ref),
            node_refs,
            index,
            include,
            include_inferred,
            include_stale_candidates,
        )
    for relation_ref in view.get("relation_refs", []):
        _add_relation(
            str(relation_ref),
            relation_refs,
            node_refs,
            index,
            include,
            include_inferred,
            include_stale_candidates,
        )
    for debt_ref in view.get("debt_refs", []):
        _add_debt(str(debt_ref), debt_refs, index)
    for detail_ref in view.get("detail_refs", []):
        _append_scoped_detail_ref(detail_refs, str(detail_ref), include)


def _add_debt(debt_ref: str, debt_refs: list[str], index: dict[str, Any]) -> None:
    if index["debt_status_by_id"].get(debt_ref) == "open":
        _append_unique(debt_refs, debt_ref)


def _select_or_generate_artifact_refs(
    *,
    request: dict[str, Any],
    index: dict[str, Any],
    artifact_pair: ArtifactPair,
    node_refs: list[str],
    relation_refs: list[str],
    view_refs: list[str],
    debt_refs: list[str],
    detail_refs: list[str],
    target_resolutions: list[TargetResolution],
    task_relevance: set[str],
) -> tuple[str, str, PendingArtifactPair | None]:
    if artifact_pair.complete:
        assert artifact_pair.bundle_ref is not None
        assert artifact_pair.manifest_ref is not None
        return artifact_pair.bundle_ref, artifact_pair.manifest_ref, None

    return _generate_task_artifacts(
        request=request,
        index=index,
        node_refs=node_refs,
        relation_refs=relation_refs,
        view_refs=view_refs,
        debt_refs=debt_refs,
        detail_refs=detail_refs,
        target_resolutions=target_resolutions,
        task_relevance=task_relevance,
    )


def _generate_task_artifacts(
    *,
    request: dict[str, Any],
    index: dict[str, Any],
    node_refs: list[str],
    relation_refs: list[str],
    view_refs: list[str],
    debt_refs: list[str],
    detail_refs: list[str],
    target_resolutions: list[TargetResolution],
    task_relevance: set[str],
) -> tuple[str, str, PendingArtifactPair]:
    slug = _slugify_task_id(request["task"]["id"])
    bundle_path = GENERATED_DIR / f"{slug}.bundle.yaml"
    manifest_path = GENERATED_DIR / f"{slug}.manifest.yaml"

    bundle = _build_generated_bundle(
        request=request,
        index=index,
        node_refs=node_refs,
        relation_refs=relation_refs,
        view_refs=view_refs,
        debt_refs=debt_refs,
        detail_refs=detail_refs,
        target_resolutions=target_resolutions,
        bundle_ref=_relative_ref(bundle_path),
        manifest_ref=_relative_ref(manifest_path),
        task_relevance=task_relevance,
    )
    manifest = _build_generated_manifest(
        request=request,
        node_refs=node_refs,
        relation_refs=relation_refs,
        view_refs=view_refs,
        debt_refs=debt_refs,
        detail_refs=detail_refs,
        target_resolutions=target_resolutions,
    )

    _assert_valid_artifact(bundle, BUNDLE_SCHEMA)
    _assert_valid_artifact(manifest, MANIFEST_SCHEMA)
    pending_pair = PendingArtifactPair(
        bundle_path=bundle_path,
        manifest_path=manifest_path,
        bundle_text=yaml.safe_dump(bundle, sort_keys=False, allow_unicode=False),
        manifest_text=yaml.safe_dump(manifest, sort_keys=False, allow_unicode=False),
    )
    return _relative_ref(bundle_path), _relative_ref(manifest_path), pending_pair


def _write_generated_artifact_pair(
    *,
    bundle_path: Path,
    manifest_path: Path,
    bundle_text: str,
    manifest_text: str,
) -> None:
    try:
        _ensure_generated_directory()
        existing_refs = [
            _relative_ref(path)
            for path in (bundle_path, manifest_path)
            if path.exists() or path.is_symlink()
        ]
        if existing_refs:
            raise ContinuitySelectionError(
                code="generated_artifact_exists",
                message="A provisional task artifact already occupies the generated path.",
                detail={"existing_refs": existing_refs},
                hint="Review or remove the existing provisional pair; generate_missing never overwrites it.",
            )

        bundle_linked = False
        with tempfile.TemporaryDirectory(prefix=".continuity-stage-", dir=GENERATED_DIR) as stage_dir:
            stage_root = Path(stage_dir)
            staged_bundle = stage_root / bundle_path.name
            staged_manifest = stage_root / manifest_path.name
            staged_bundle.write_text(bundle_text, encoding="utf-8")
            staged_manifest.write_text(manifest_text, encoding="utf-8")
            try:
                os.link(staged_bundle, bundle_path)
                bundle_linked = True
                os.link(staged_manifest, manifest_path)
            except OSError:
                if bundle_linked:
                    bundle_path.unlink(missing_ok=True)
                raise
    except ContinuitySelectionError:
        raise
    except OSError as error:
        raise ContinuitySelectionError(
            code="artifact_write_failed",
            message="The provisional bundle and manifest pair could not be committed.",
            detail={
                "bundle_ref": _display_path(bundle_path),
                "manifest_ref": _display_path(manifest_path),
                "error": str(error),
            },
            hint="Repair generated-directory permissions or path integrity and retry; partial pair output is removed.",
        ) from error


def _ensure_generated_directory() -> None:
    root = PROJECT_ROOT.resolve()
    try:
        relative_parts = GENERATED_DIR.relative_to(PROJECT_ROOT).parts
    except ValueError as error:
        raise ContinuitySelectionError(
            code="generated_path_invalid",
            message="The configured generated directory is outside PROJECT_ROOT.",
            detail={"generated_dir": str(GENERATED_DIR)},
            hint="Configure generated output under the repository var directory.",
        ) from error

    cursor = PROJECT_ROOT
    for part in relative_parts:
        cursor = cursor / part
        if cursor.exists() or cursor.is_symlink():
            if cursor.is_symlink() or not cursor.is_dir():
                raise ContinuitySelectionError(
                    code="generated_path_invalid",
                    message="A generated-directory component is a symbolic link or non-directory.",
                    detail={"path": _display_path(cursor)},
                    hint="Use canonical directories under PROJECT_ROOT for provisional output.",
                )
        else:
            cursor.mkdir()
        try:
            cursor.resolve(strict=True).relative_to(root)
        except (OSError, RuntimeError, ValueError) as error:
            raise ContinuitySelectionError(
                code="generated_path_invalid",
                message="A generated-directory component resolves outside PROJECT_ROOT.",
                detail={"path": _display_path(cursor)},
                hint="Remove path indirection and keep generated output under PROJECT_ROOT.",
            ) from error


def _build_generated_bundle(
    *,
    request: dict[str, Any],
    index: dict[str, Any],
    node_refs: list[str],
    relation_refs: list[str],
    view_refs: list[str],
    debt_refs: list[str],
    detail_refs: list[str],
    target_resolutions: list[TargetResolution],
    bundle_ref: str,
    manifest_ref: str,
    task_relevance: set[str],
) -> dict[str, Any]:
    selected_refs = node_refs + relation_refs + view_refs + debt_refs
    include = set(request["source_scope"]["include"])
    constraints = request.get("constraints", {})
    consulted = _merge_consulted_items(
        _consulted_items(selected_refs, index),
        _target_consulted_items(target_resolutions),
    )
    return {
        "schema_version": "continuity-bundle/v0",
        "task": request["task"],
        "generated_at": datetime.now().astimezone().isoformat(timespec="seconds"),
        "sources": {"consulted": consulted},
        "node_refs": node_refs,
        "relation_refs": relation_refs,
        "view_refs": view_refs,
        "concentrated_context": [
            f"Task: {request['task']['summary']}",
            "This bundle was generated from repo-local continuity graph refs selected by target_refs and relation expansion.",
            "Generated artifacts are provisional recovery surfaces until reviewed and promoted.",
        ],
        "read_elision": _read_elision_policy(
            relation_refs=relation_refs,
            debt_refs=debt_refs,
            detail_refs=detail_refs,
            index=index,
            include=include,
            bundle_ref=bundle_ref,
            manifest_ref=manifest_ref,
            task_relevance=task_relevance,
        ),
        "constraints": _constraint_summaries(request),
        "missing": [
            {
                "id": f"task-specific-evidence.{_slugify_task_id(request['task']['id'])}",
                "reason": "No pre-existing task-specific bundle or manifest existed before generation.",
                "impact": "Generated context depends on selected repo-local graph refs and still needs task-specific review.",
            }
        ],
        "inferred": (
            [
                {
                    "claim": "Selected graph refs are relevant to the task because the caller supplied target_refs or allowed default repo-local recovery refs.",
                    "basis": "continuity_bundle deterministic selection in repo_local mode.",
                    "status": "inferred",
                }
            ]
            if constraints.get("include_inferred", True)
            else []
        ),
        "stale_candidates": [],
        "handoff": {
            "next_action": "Review generated bundle and manifest, then promote or replace them with confirmed continuity artifacts if they become durable.",
            "detail_refs": detail_refs,
        },
    }


def _task_relevance(
    *,
    request: dict[str, Any],
    target_resolutions: list[TargetResolution],
    relation_refs: list[str],
    debt_refs: list[str],
    index: dict[str, Any],
) -> set[str]:
    exact_refs = set(relation_refs + debt_refs)
    text_parts = [str(request["task"]["id"]), str(request["task"]["summary"])]
    for resolution in target_resolutions:
        text_parts.append(resolution.requested_ref)
        if resolution.identity is not None:
            exact_refs.add(resolution.identity)
            text_parts.append(resolution.identity)
        if resolution.path_ref is not None:
            exact_refs.add(resolution.path_ref)
            text_parts.append(resolution.path_ref)
    task_text = " ".join(text_parts).casefold()

    relevance: set[str] = set()
    if exact_refs & ACTIVATION_RELEVANCE_REFS or any(term in task_text for term in ACTIVATION_RELEVANCE_TERMS):
        relevance.add("activation")
    if (
        request["output"].get("artifact_mode", "existing_only") == "generate_missing"
        or exact_refs & GENERATION_RELEVANCE_REFS
        or any(term in task_text for term in GENERATION_RELEVANCE_TERMS)
    ):
        relevance.add("generation")
    if any(
        index["data_by_id"].get(relation_ref, {}).get("type") == "stale_propagates_to"
        for relation_ref in relation_refs
    ) or any(resolution.source_status in {"stale", "superseded"} for resolution in target_resolutions):
        relevance.add("stale")
    return relevance


def _append_task_local_detail_refs(detail_refs: list[str], task_relevance: set[str], include: set[str]) -> None:
    if "activation" in task_relevance:
        _append_scoped_detail_ref(detail_refs, PENDING_ACTIVATION_DECISION_REF, include)
    if "generation" in task_relevance:
        _append_scoped_detail_ref(detail_refs, GENERATED_ARTIFACT_LIFECYCLE_REF, include)


def _read_elision_policy(
    *,
    relation_refs: list[str],
    debt_refs: list[str],
    detail_refs: list[str],
    index: dict[str, Any],
    include: set[str],
    bundle_ref: str,
    manifest_ref: str,
    task_relevance: set[str],
) -> dict[str, object]:
    active_escalation_refs = _active_escalation_refs(
        relation_refs=relation_refs,
        debt_refs=debt_refs,
        detail_refs=detail_refs,
        index=index,
        task_relevance=task_relevance,
    )
    _validate_task_local_escalation(
        active_escalation_refs=active_escalation_refs,
        relation_refs=relation_refs,
        debt_refs=debt_refs,
        index=index,
        task_relevance=task_relevance,
    )
    docs_permitted = "docs" in include
    status = "partial" if active_escalation_refs else "supported"
    summary = "Use this continuity surface first; detail_refs are escalation refs, not a default reading list."
    safe_without_detail_read = [
        "Orient to the selected task, graph refs, known pending decisions, and next action.",
        "Continue planning or low-risk documentation work when the action does not change public behavior, schemas, runtime activation, or files listed in detail_refs.",
        "Report current continuity state and relevant refs without promoting unrelated pending decisions.",
    ]
    basis_refs = [
        "docs/coherence-policy.md",
        "docs/read-elision.md",
        "docs/mcp-continuity-bundle-contract.md",
    ]
    if not docs_permitted:
        status = "not_supported"
        summary = "Read elision is not supported because source_scope excludes the policy documents that justify it."
        safe_without_detail_read = [
            "Report only that the permitted refs were selected and that deeper task interpretation still requires reading the selected bundle and manifest."
        ]
        basis_refs = [bundle_ref, manifest_ref]
    return {
        "status": status,
        "summary": summary,
        "safe_without_detail_read": safe_without_detail_read,
        "must_read_detail_when": [
            "The action edits source, schemas, deployment, activation, plugin packaging, or files named in detail_refs.",
            "The action depends on missing, inferred, stale, debt, or pending-decision material.",
            "The action changes public I/O, runtime registration, global configuration, generated artifact promotion, or ownership boundaries.",
        ],
        "active_escalation_refs": active_escalation_refs,
        "basis_refs": basis_refs,
    }


def _validate_task_local_escalation(
    *,
    active_escalation_refs: list[dict[str, str]],
    relation_refs: list[str],
    debt_refs: list[str],
    index: dict[str, Any],
    task_relevance: set[str],
) -> None:
    required_refs: list[str] = []
    for relation_ref in relation_refs:
        relation_type = str(index["data_by_id"].get(relation_ref, {}).get("type"))
        if relation_type in ESCALATION_REASON_BY_RELATION_TYPE:
            _append_unique(required_refs, relation_ref)
    for debt_ref in debt_refs:
        _append_unique(required_refs, debt_ref)
    if "activation" in task_relevance:
        _append_unique(required_refs, PENDING_ACTIVATION_DECISION_REF)
    if "generation" in task_relevance:
        _append_unique(required_refs, GENERATED_ARTIFACT_LIFECYCLE_REF)

    actual_refs = [item["ref"] for item in active_escalation_refs]
    violations: list[dict[str, str]] = []
    for required_ref in required_refs:
        if required_ref not in actual_refs:
            violations.append(
                {
                    "artifact_ref": "read_elision.active_escalation_refs",
                    "constraint": "task_local_escalation",
                    "field": "active_escalation_refs",
                    "required_ref": required_ref,
                    "reason": "A selected task dependency has no active escalation witness.",
                }
            )
    for category, category_ref in (
        ("activation", PENDING_ACTIVATION_DECISION_REF),
        ("generation", GENERATED_ARTIFACT_LIFECYCLE_REF),
    ):
        if category not in task_relevance and category_ref in actual_refs:
            violations.append(
                {
                    "artifact_ref": "read_elision.active_escalation_refs",
                    "constraint": "task_local_escalation",
                    "field": "active_escalation_refs",
                    "unrelated_ref": category_ref,
                    "reason": f"The {category} escalation is unrelated to the selected task surface.",
                }
            )
    if violations:
        raise ContinuitySelectionError(
            code="artifact_constraints_unsatisfied",
            message="Task-local read-elision escalation requirements are not satisfied.",
            detail={"violations": violations},
            hint="Include the required task-local refs and remove unrelated activation or generation escalation.",
        )


def _active_escalation_refs(
    *,
    relation_refs: list[str],
    debt_refs: list[str],
    detail_refs: list[str],
    index: dict[str, Any],
    task_relevance: set[str],
) -> list[dict[str, str]]:
    escalation_refs: list[dict[str, str]] = []
    for relation_ref in relation_refs:
        relation = index["data_by_id"].get(relation_ref, {})
        relation_type = relation.get("type")
        reason = ESCALATION_REASON_BY_RELATION_TYPE.get(str(relation_type))
        if reason is not None:
            _append_escalation_ref(
                escalation_refs,
                relation_ref,
                reason,
            )
    for debt_ref in debt_refs:
        _append_escalation_ref(
            escalation_refs,
            debt_ref,
            "Selected continuity debt remains unresolved.",
        )
    if "activation" in task_relevance and PENDING_ACTIVATION_DECISION_REF in detail_refs:
        _append_escalation_ref(
            escalation_refs,
            PENDING_ACTIVATION_DECISION_REF,
            "Runtime activation path is still a pending human decision.",
        )
    if "generation" in task_relevance and GENERATED_ARTIFACT_LIFECYCLE_REF in detail_refs:
        _append_escalation_ref(
            escalation_refs,
            GENERATED_ARTIFACT_LIFECYCLE_REF,
            "Generated artifacts require lifecycle review before promotion or reuse as durable truth.",
        )
    return escalation_refs


def _append_escalation_ref(items: list[dict[str, str]], ref: str, reason: str) -> None:
    if any(item["ref"] == ref for item in items):
        return
    items.append({"ref": ref, "reason": reason})


def _build_generated_manifest(
    *,
    request: dict[str, Any],
    node_refs: list[str],
    relation_refs: list[str],
    view_refs: list[str],
    debt_refs: list[str],
    detail_refs: list[str],
    target_resolutions: list[TargetResolution],
) -> dict[str, Any]:
    constraints = request.get("constraints", {})
    consulted = list(node_refs + relation_refs + view_refs + debt_refs)
    for target_ref in _manifest_target_refs(target_resolutions):
        _append_unique(consulted, target_ref)
    return {
        "schema_version": "continuity-manifest/v0",
        "task": request["task"]["summary"],
        "context": {
            "current_state": "No matching durable task-specific bundle and manifest existed; generated artifacts were written under var/generated/continuity.",
            "action": "Review generated artifacts before treating them as durable continuity truth.",
            "detail_refs": detail_refs,
        },
        "consulted": consulted,
        "nodes": node_refs,
        "relations": relation_refs,
        "views": view_refs,
        "missing": [
            {
                "id": f"task-specific-evidence.{_slugify_task_id(request['task']['id'])}",
                "reason": "Generated output has not been reviewed against task-specific evidence.",
                "impact": "A future agent should not treat generated text as confirmed project truth without review.",
            }
        ],
        "inferred": (
            [
                {
                    "claim": "The selected graph surface is sufficient as a first recovery surface for this task.",
                    "basis": "Caller target_refs and repo-local relation expansion.",
                    "status": "inferred",
                }
            ]
            if constraints.get("include_inferred", True)
            else []
        ),
        "stale_candidates": [],
        "debt": debt_refs,
    }


def _consulted_items(selected_refs: list[str], index: dict[str, Any]) -> list[dict[str, str]]:
    consulted: list[dict[str, str]] = []
    for selected_ref in selected_refs:
        data = index["data_by_id"].get(selected_ref)
        path = index["id_index"].get(selected_ref)
        if not isinstance(data, dict) or path is None:
            continue
        consulted.append(
            {
                "id": selected_ref,
                "ref": _relative_ref(path),
                "status": str(data.get("status", "active")),
                "reason": _consulted_reason(data),
            }
        )
    return consulted


def _target_consulted_items(resolutions: list[TargetResolution]) -> list[dict[str, str]]:
    consulted: list[dict[str, str]] = []
    allowed_statuses = {
        "draft",
        "inferred",
        "confirmed",
        "stale",
        "superseded",
        "active",
        "open",
        "pending",
    }
    for resolution in resolutions:
        if resolution.path_ref is None or resolution.family in {"bundles", "manifests"}:
            continue
        status = resolution.source_status or "draft"
        if status not in allowed_statuses:
            status = "draft"
        consulted.append(
            {
                "id": resolution.identity or resolution.requested_ref,
                "ref": resolution.path_ref,
                "status": status,
                "reason": resolution.source_reason or "Explicit repo-local target supplied by the caller.",
            }
        )
    return consulted


def _merge_consulted_items(*groups: list[dict[str, str]]) -> list[dict[str, str]]:
    merged: list[dict[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for group in groups:
        for item in group:
            key = (item["id"], item["ref"])
            if key in seen:
                continue
            seen.add(key)
            merged.append(item)
    return merged


def _manifest_target_refs(resolutions: list[TargetResolution]) -> list[str]:
    refs: list[str] = []
    for resolution in resolutions:
        if resolution.kind == "declared_external":
            for relation_ref in resolution.related_relation_refs:
                _append_unique(refs, relation_ref)
            continue
        if resolution.identity is not None:
            _append_unique(refs, resolution.identity)
        elif resolution.path_ref is not None:
            _append_unique(refs, resolution.path_ref)
    return refs


def _consulted_reason(data: dict[str, Any]) -> str:
    for key in ("reason", "summary", "purpose"):
        value = data.get(key)
        if isinstance(value, str) and value:
            return value
    return "Selected by repo-local continuity graph expansion."


def _constraint_summaries(request: dict[str, Any]) -> list[str]:
    constraints = request.get("constraints", {})
    summaries = ["output.detail=refs_only", f"output.artifact_mode={request['output'].get('artifact_mode', 'existing_only')}"]
    for key in ("max_items", "include_inferred", "include_stale_candidates", "include_debt"):
        if key in constraints:
            summaries.append(f"constraints.{key}={constraints[key]}")
    return summaries


def _assert_valid_artifact(payload: dict[str, Any], schema_path: Path) -> None:
    errors = _validate_mapping(payload, schema_path)
    if errors:
        raise ValueError(f"Generated artifact does not match {schema_path.name}: {errors}")


def _slugify_task_id(task_id: str) -> str:
    slug = re.sub(r"[^A-Za-z0-9_.-]+", "-", task_id).strip(".-")
    return slug or "task"


def _enforce_max_items(
    request: dict[str, Any],
    node_refs: list[str],
    relation_refs: list[str],
    view_refs: list[str],
) -> None:
    max_items = request.get("constraints", {}).get("max_items")
    if max_items is None:
        return
    selected_count = len(node_refs) + len(relation_refs) + len(view_refs)
    if selected_count > max_items:
        raise SelectionTooLargeError(max_items=max_items, selected_count=selected_count)


def _looks_like_repo_path_ref(ref: str) -> bool:
    return ref == "README.md" or ref.startswith(("docs/", "examples/")) or Path(ref).is_absolute() or "/" in ref


def _validate_included_source_path(path: Path, family_dir: Path) -> None:
    try:
        resolved = path.resolve(strict=True)
        resolved.relative_to(PROJECT_ROOT.resolve())
        resolved.relative_to(family_dir.resolve())
    except (OSError, RuntimeError, ValueError) as error:
        raise ContinuitySelectionError(
            code="source_scope_violation",
            message="An included source path resolves outside its permitted family directory.",
            detail={"source_ref": _display_path(path)},
            hint="Replace the escaping symbolic link with a regular repo-local family file.",
        ) from error
    if path.is_symlink() or not resolved.is_file():
        raise ContinuitySelectionError(
            code="source_scope_violation",
            message="An included source is not a canonical regular file.",
            detail={"source_ref": _display_path(path), "resolved_path": str(resolved)},
            hint="Use a regular file directly inside the permitted family directory.",
        )


def _validated_repo_file_ref(ref: str) -> str:
    ref = _normalized_repo_path_ref(ref)
    candidate = Path(ref)

    root = PROJECT_ROOT.resolve()
    try:
        resolved = (PROJECT_ROOT / candidate).resolve(strict=True)
    except (OSError, RuntimeError) as error:
        raise ContinuitySelectionError(
            code="unknown_target_ref",
            message="A repo-local path target does not resolve to an existing file.",
            detail={"unknown_target_refs": [ref], "error": str(error)},
            hint="Use an existing regular file under this repository.",
        ) from error
    try:
        relative = resolved.relative_to(root)
    except ValueError as error:
        raise ContinuitySelectionError(
            code="invalid_target_ref",
            message="A repo-local path target resolves outside PROJECT_ROOT.",
            detail={"target_ref": ref, "resolved_path": str(resolved)},
            hint="Remove traversal or symbolic-link escape from the target path.",
        ) from error
    if not resolved.is_file():
        raise ContinuitySelectionError(
            code="invalid_target_ref",
            message="A repo-local path target does not resolve to a regular file.",
            detail={"target_ref": ref, "resolved_path": str(resolved)},
            hint="Use a regular file rather than a directory or special file.",
        )
    return relative.as_posix()


def _normalized_repo_path_ref(ref: str) -> str:
    candidate = Path(ref)
    if (
        not ref
        or candidate.is_absolute()
        or any(part in {"", ".", ".."} for part in candidate.parts)
        or candidate.as_posix() != ref
    ):
        raise ContinuitySelectionError(
            code="invalid_target_ref",
            message="A repo-local path target is not a normalized relative path.",
            detail={"target_ref": ref},
            hint="Use a normalized repository-relative path without '.', '..', or an absolute prefix.",
        )
    return candidate.as_posix()


def _source_family_for_ref(ref: str) -> str | None:
    if ref == "README.md" or ref.startswith("docs/"):
        return "docs"
    for family, directory in EXAMPLE_DIR_BY_FAMILY.items():
        prefix = f"examples/{directory.name}/"
        if ref.startswith(prefix):
            return family
    if ref.startswith(("examples/acceptance/", "examples/decisions/", "examples/mcp/")):
        return "docs"
    return None


def _append_scoped_detail_ref(items: list[str], ref: str, include: set[str]) -> None:
    family = _source_family_for_ref(ref)
    if family is not None and family in include:
        _append_unique(items, ref)


def _display_path(path: Path) -> str:
    try:
        return _relative_ref(path)
    except ValueError:
        return str(path)


def _relative_ref(path: Path) -> str:
    return path.relative_to(PROJECT_ROOT).as_posix()


def _append_unique(items: list[str], item: str) -> None:
    if item not in items:
        items.append(item)


class SelectionTooLargeError(ValueError):
    def __init__(self, *, max_items: int, selected_count: int) -> None:
        super().__init__("selected graph item count exceeds constraints.max_items")
        self.max_items = max_items
        self.selected_count = selected_count
