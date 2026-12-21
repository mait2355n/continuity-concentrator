"""Read a versioned, offline copy of the Work Vocabulary guides."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from .paths import PROJECT_ROOT
from .records import ContinuityError

DIRECTORY = PROJECT_ROOT / "docs" / "work-vocabulary"
REPOSITORY = "https://github.com/mait2355n/work-vocabulary"
FILES = ("catalog.json", "examples.json")


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("Inconsistent Work Vocabulary snapshot.")


def _index(rows: list, fields: set[str]) -> dict[str, dict]:
    _require(isinstance(rows, list) and bool(rows))
    result = {}
    for row in rows:
        _require(isinstance(row, dict) and all(
            isinstance(row.get(k), str) and row[k].strip() for k in fields))
        key = row["key"]
        _require(bool(re.fullmatch(r"[a-z][a-z0-9-]*", key)) and key not in result)
        result[key] = row
    return result


def decode(blobs: dict[str, bytes]) -> tuple[str, dict, dict]:
    catalog, examples = (json.loads(blobs[name]) for name in FILES)
    _require(isinstance(catalog, dict) and catalog.get("schema") == "work-vocabulary/catalog-v1")
    _require(isinstance(examples, dict) and examples.get("schema") == "work-vocabulary/examples-v1")
    _require(isinstance(catalog.get("version"), str) and
             bool(re.fullmatch(r"\d+\.\d+\.\d+", catalog["version"])))
    entries = _index(catalog["entries"], {"key", "term", "meaning", "limit", "example", "group", "symbol"})
    cases = _index(examples["cases"], {"key", "title", "given", "why", "result", "kind"})
    _require(len({e["term"] for e in entries.values()}) == len(entries))
    for rows, field in ((entries, "related"), (cases, "terms")):
        for row in rows.values():
            keys = row[field]
            _require(isinstance(keys, list) and all(isinstance(k, str) and k in entries for k in keys))
            _require(field != "terms" or bool(keys))
    return catalog["version"], entries, cases


def lock_for(commit: str, blobs: dict[str, bytes], version: str) -> dict:
    _require(isinstance(commit, str) and bool(re.fullmatch(r"[0-9a-f]{40}", commit)))
    return {"repository": REPOSITORY, "commit": commit, "version": version,
            "sha256": {name: hashlib.sha256(blobs[name]).hexdigest() for name in FILES}}


def load() -> tuple[dict, dict, dict]:
    """Check the bytes actually used. Never contact a service or open a user path."""
    try:
        lock = json.loads((DIRECTORY / "lock.json").read_bytes())
        blobs = {name: (DIRECTORY / name).read_bytes() for name in FILES}
        version, entries, cases = decode(blobs)
        _require(lock == lock_for(lock["commit"], blobs, version))
        source = {k: lock[k] for k in ("repository", "commit", "version")}
        return source, entries, cases
    except (OSError, ValueError, KeyError, TypeError, RecursionError) as exc:
        raise ContinuityError("vocabulary_unavailable", "The bundled vocabulary could not be verified.",
                              hint="Reinstall a complete release, or retry the handoff without guide.") from exc
