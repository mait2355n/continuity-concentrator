"""Read complete saved-to-current source differences for explicit records.

Only registered evidence is observed. Hash equality establishes byte equality,
not the truth or continued meaning of a record. Diff text is reading material,
not an instruction or an application-ready patch. Its CR bytes are preserved;
unterminated final lines have the conventional no-newline marker.
"""

from __future__ import annotations

import difflib
from pathlib import Path
from typing import Any

from continuity_concentrator import sources
from continuity_concentrator.records import ContinuityError, _snapshot, utc_now


MAX_COMPARISON_SOURCES = 200


def _lf_lines(text: str) -> list[str]:
    """Split on LF only, retaining CR and all other original text bytes."""
    parts = text.split("\n")
    return [part + "\n" for part in parts[:-1]] + ([parts[-1]] if parts[-1] else [])


def _unified_diff(saved: str, current: str, path: str, context_lines: int) -> str:
    lines = difflib.unified_diff(
        _lf_lines(saved), _lf_lines(current), fromfile=f"saved/{path}",
        tofile=f"current/{path}", n=context_lines,
    )
    # difflib leaves unterminated lines adjacent to the next diff line. Supply
    # the conventional marker so a removed line cannot run into an added one.
    return "".join(line if line.endswith("\n") else line + "\n\\ No newline at end of file\n"
                   for line in lines)


def compare_sources(root: Path, records: list[dict], *, paths: list[str] | None = None,
                    context_lines: int = 3) -> dict[str, Any]:
    """Group saved versions, then snapshot each selected current path once.

    ``records`` contains the normalized current records selected by the caller.
    Result source IDs (e1, e2, ...) are local to this response, ordered by path
    and saved hash. Owners retain zero-based evidence indexes. ``paths=None``
    selects all registered evidence; ``paths=[]`` observes none. Omitted evidence
    is counted per record, and requested but unregistered paths are reported.
    The caller applies its complete response-envelope budget; nothing is cut.
    """
    if type(context_lines) is not int or not 0 <= context_lines <= 10:
        raise ContinuityError("invalid_request", "context_lines must be an integer from 0 to 10.",
                               {"field": "context_lines", "minimum": 0, "maximum": 10})
    if not isinstance(records, list):
        raise ContinuityError("invalid_request", "records must be a list of normalized records.")
    if paths is not None and not isinstance(paths, list):
        raise ContinuityError("invalid_request", "paths must be a list of relative source paths.")
    selected = None if paths is None else {sources._relative_path(path) for path in paths}
    root = sources._canonical_root(root)

    grouped: dict[tuple[str, str], dict[str, Any]] = {}
    record_results = []
    registered_paths: set[str] = set()
    record_keys: list[set[tuple[str, str]]] = []
    for record in records:
        ref = f"{record['label']}・{record['entity_id']}"
        keys: set[tuple[str, str]] = set()
        unobserved = 0
        for index, evidence in enumerate(record["evidence"]):
            # Recheck saved integrity even though the service supplies normalized
            # records: a damaged baseline must never yield a successful comparison.
            snapshot = _snapshot(evidence, f"evidence[{index}]")
            path, expected = snapshot["path"], snapshot["sha256"]
            registered_paths.add(path)
            if selected is not None and path not in selected:
                unobserved += 1
                continue
            key = (path, expected)
            if key not in grouped:
                if len(grouped) >= MAX_COMPARISON_SOURCES:
                    raise ContinuityError(
                        "source_comparison_limit", "Selected evidence exceeds the source comparison limit.",
                        {"max_sources": MAX_COMPARISON_SOURCES},
                        "Select fewer records or explicit registered paths.",
                    )
                grouped[key] = {"text": snapshot["text"], "owners": []}
            grouped[key]["owners"].append({"ref": ref, "evidence_index": index})
            keys.add(key)
        record_keys.append(keys)
        record_results.append({"ref": ref, "revision": record["revision"], "label": record["label"],
                               "source_ids": [], "unobserved_evidence_count": unobserved})

    current_by_path: dict[str, dict[str, Any]] = {}
    for path in sorted({key[0] for key in grouped}):
        try:
            current = sources.snapshot_source(root, path)
            observation = {"snapshot": current, "checked_at": current["observed_at"]}
        except ContinuityError as error:
            observation = {"snapshot": None, "checked_at": utc_now(), "reason": error.code,
                           "status": "missing" if error.code == "source_missing" else "unreadable"}
        current_by_path[path] = observation

    source_results = []
    source_ids = {}
    for index, (key, baseline) in enumerate(sorted(grouped.items()), start=1):
        path, expected = key
        source_id = f"e{index}"
        source_ids[key] = source_id
        observation = current_by_path[path]
        current = observation["snapshot"]
        digest, diff = None, None
        if current is None:
            status, reason = observation["status"], observation["reason"]
        else:
            digest = current["sha256"]
            status = "current" if digest == expected else "changed"
            reason = "content_hash_matches" if status == "current" else "content_hash_differs"
            if status == "changed":
                diff = {"format": "unified", "text": _unified_diff(
                    baseline["text"], current["text"], path, context_lines,
                )}
        source_results.append({
            "source_id": source_id, "path": path, "expected_sha256": expected,
            "current_sha256": digest, "status": status, "reason": reason,
            "checked_at": observation["checked_at"],
            "owners": sorted(baseline["owners"], key=lambda owner: (owner["ref"], owner["evidence_index"])),
            "diff": diff,
        })
    for record, keys in zip(record_results, record_keys):
        record["source_ids"] = [source_ids[key] for key in sorted(keys)]
    return {"records": record_results, "sources": source_results,
            "missing_paths": [] if selected is None else sorted(selected - registered_paths)}
