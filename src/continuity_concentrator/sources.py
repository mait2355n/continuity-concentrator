"""Bounded, read-only local source adapters for the continuity v1 register.

All symlinks below a project root are rejected. Discovery prunes hidden
components and node_modules, __pycache__, build, dist, venv, target, coverage,
and vendor directories, reporting each pruned path. Source content is at most
1 MiB; excerpts contain whole lines and use next_line for lossless continuation.
These functions observe local bytes, never the truth of claims about them.
"""

from __future__ import annotations

import errno
import fnmatch
import hashlib
import os
import re
import stat
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path, PurePosixPath
from typing import Any, Iterator

from continuity_concentrator.records import ContinuityError, json_bytes, utc_now


MAX_SOURCE_BYTES = 1_048_576
DEFAULT_EXCLUDED_DIRS = frozenset(
    {"node_modules", "__pycache__", "build", "dist", "venv", "target", "coverage", "vendor"}
)
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")
_DIRECTORY_FLAGS = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
_FILE_FLAGS = os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK


def _positive_int(value: int, name: str, maximum: int | None = None) -> int:
    if type(value) is not int or value < 1 or (maximum is not None and value > maximum):
        raise ContinuityError(
            "invalid_request", f"{name} must be a positive integer within its supported limit.",
            {"field": name, "maximum": maximum},
        )
    return value


def _relative_path(path: str, *, pattern: bool = False) -> str:
    if (not isinstance(path, str) or not path or "\x00" in path or "\\" in path
            or PurePosixPath(path).is_absolute() or ".." in path.split("/")):
        raise ContinuityError("invalid_source_path", "Use a relative POSIX path without '..'.", {"path": path})
    normalized = PurePosixPath(path).as_posix()
    if normalized == "." or len(normalized.split("/")) > 256 or len(normalized) > 4096:
        raise ContinuityError("invalid_source_path", "Use a file path with at most 256 components and 4096 characters.",
                               {"path": path})
    try:
        normalized.encode("utf-8")
    except UnicodeEncodeError as error:
        raise ContinuityError("invalid_source_path", "Source paths must encode as UTF-8.") from error
    return normalized


def _canonical_root(root: Path) -> Path:
    try:
        resolved = Path(root).resolve(strict=True)
        if not resolved.is_dir():
            raise ValueError("not a directory")
        return resolved
    except (OSError, ValueError, TypeError, RuntimeError) as error:
        raise ContinuityError("source_root_invalid", "Project root must be an existing directory.") from error


def _source_error(error: OSError, path: str) -> ContinuityError:
    code = {
        errno.ENOENT: "source_missing",
        errno.ELOOP: "source_symlink",
        errno.ENOTDIR: "source_not_file",
    }.get(error.errno, "source_unreadable")
    return ContinuityError(code, "The source could not be read as a regular in-root file.",
                           {"path": path, "errno": error.errno})


@contextmanager
def _source_fd(root: Path, path: str) -> Iterator[tuple[int, int, str]]:
    """Anchor every descendant lookup to an open directory, with no link following."""
    descriptors: list[int] = []
    try:
        directory = os.open(root, _DIRECTORY_FLAGS)
        descriptors.append(directory)
        parts = path.split("/")
        for part in parts[:-1]:
            entry = os.stat(part, dir_fd=directory, follow_symlinks=False)
            if stat.S_ISLNK(entry.st_mode):
                raise ContinuityError("source_symlink", "Source symlinks are not supported.", {"path": path})
            directory = os.open(part, _DIRECTORY_FLAGS, dir_fd=directory)
            descriptors.append(directory)
        entry = os.stat(parts[-1], dir_fd=directory, follow_symlinks=False)
        if stat.S_ISLNK(entry.st_mode):
            raise ContinuityError("source_symlink", "Source symlinks are not supported.", {"path": path})
        if not stat.S_ISREG(entry.st_mode):
            raise ContinuityError("source_not_file", "Source must be a regular file.", {"path": path})
        source = os.open(parts[-1], _FILE_FLAGS, dir_fd=directory)
        descriptors.append(source)
        if not stat.S_ISREG(os.fstat(source).st_mode):
            raise ContinuityError("source_not_file", "Source must be a regular file.", {"path": path})
        yield source, directory, parts[-1]
    except OSError as error:
        raise _source_error(error, path) from error
    finally:
        for descriptor in reversed(descriptors):
            os.close(descriptor)


def _signature(info: os.stat_result) -> tuple[int, ...]:
    return (info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_mode)


def _read_bounded(descriptor: int, maximum: int) -> bytes:
    chunks: list[bytes] = []
    remaining = maximum + 1
    while remaining:
        chunk = os.read(descriptor, min(65_536, remaining))
        if not chunk:
            break
        chunks.append(chunk)
        remaining -= len(chunk)
    return b"".join(chunks)


def _current_bytes(root: Path, path: str, maximum: int = MAX_SOURCE_BYTES) -> bytes:
    with _source_fd(root, path) as (descriptor, directory, name):
        before = os.fstat(descriptor)
        if before.st_size > maximum:
            raise ContinuityError("source_too_large", "Source exceeds the supported byte limit.",
                                   {"path": path, "max_bytes": maximum, "size_bytes": before.st_size})
        content = _read_bounded(descriptor, maximum)
        after = os.fstat(descriptor)
        try:
            at_path = os.stat(name, dir_fd=directory, follow_symlinks=False)
            # Reopen from root to detect ancestor replacement as well as file replacement.
            with _source_fd(root, path) as (current, _, __):
                current_path = os.fstat(current)
        except ContinuityError as error:
            raise ContinuityError("source_unstable", "Source changed during the read.", {"path": path}) from error
        except OSError as error:
            raise ContinuityError("source_unstable", "Source changed during the read.", {"path": path}) from error
        if len(content) > maximum:
            raise ContinuityError("source_too_large", "Source exceeds the supported byte limit.",
                                   {"path": path, "max_bytes": maximum})
        if (len(content) != before.st_size or _signature(before) != _signature(after)
                or _signature(before) != _signature(at_path) or _signature(before) != _signature(current_path)):
            raise ContinuityError("source_unstable", "Source changed during the read.", {"path": path})
        return content


def _decode(content: bytes, path: str) -> str:
    try:
        text = content.decode("utf-8", errors="strict")
    except UnicodeDecodeError as error:
        raise ContinuityError("source_invalid_utf8", "Source is not valid UTF-8.", {"path": path}) from error
    if "\x00" in text:
        raise ContinuityError("source_binary", "NUL-containing binary sources are unsupported.", {"path": path})
    return text


def snapshot_source(root: Path, path: str, *, max_bytes: int = MAX_SOURCE_BYTES) -> dict[str, Any]:
    """Preserve stable UTF-8 bytes and a content hash without modifying the source."""
    _positive_int(max_bytes, "max_bytes", MAX_SOURCE_BYTES)
    path = _relative_path(path)
    content = _current_bytes(_canonical_root(root), path, max_bytes)
    return {"path": path, "sha256": hashlib.sha256(content).hexdigest(), "size_bytes": len(content),
            "observed_at": utc_now(), "text": _decode(content, path)}


def _evidence_locator(evidence: dict[str, Any]) -> tuple[str, str]:
    if not isinstance(evidence, dict):
        raise ContinuityError("invalid_evidence", "Evidence must be an object.")
    path = _relative_path(evidence.get("path"))
    expected = evidence.get("sha256")
    if not isinstance(expected, str) or _SHA256.fullmatch(expected) is None:
        raise ContinuityError("invalid_evidence", "Evidence needs a lowercase SHA-256 digest.", {"path": path})
    return path, expected


def check_evidence(root: Path, evidence: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Compare snapshots with whole live bytes; an empty result establishes nothing."""
    root = _canonical_root(root)
    if not isinstance(evidence, list) or len(evidence) > 100:
        raise ContinuityError("invalid_evidence", "Evidence must be a list of at most 100 snapshots.")
    results = []
    for item in evidence:
        path, expected = _evidence_locator(item)
        current = None
        try:
            content = _current_bytes(root, path)
            current = hashlib.sha256(content).hexdigest()
            _decode(content, path)
            status = "current" if current == expected else "changed"
            reason = "content_hash_matches" if status == "current" else "content_hash_differs"
        except ContinuityError as error:
            status = "missing" if error.code == "source_missing" else "unreadable"
            reason = error.code
        results.append({"path": path, "status": status, "expected_sha256": expected,
                        "current_sha256": current, "checked_at": utc_now(), "reason": reason})
    return results


def _with_size(payload: dict[str, Any]) -> dict[str, Any]:
    payload["bytes"] = 0
    while True:
        size = json_bytes(payload)
        if size == payload["bytes"]:
            return payload
        payload["bytes"] = size


def read_excerpt(root: Path, evidence: dict[str, Any], *, start_line: int = 1,
                 line_count: int = 40, max_bytes: int = 16_384,
                 allow_changed: bool = False) -> dict[str, Any]:
    """Read complete lines within the canonical-JSON byte budget, checking freshness."""
    _positive_int(start_line, "start_line")
    _positive_int(line_count, "line_count", 500)
    _positive_int(max_bytes, "max_bytes")
    if type(allow_changed) is not bool:
        raise ContinuityError("invalid_request", "allow_changed must be boolean.")
    path, expected = _evidence_locator(evidence)
    content = _current_bytes(_canonical_root(root), path)
    current = hashlib.sha256(content).hexdigest()
    freshness = "current" if current == expected else "changed"
    if freshness == "changed" and not allow_changed:
        raise ContinuityError("source_changed", "Source differs from the saved evidence snapshot.",
                               {"path": path, "expected_sha256": expected, "current_sha256": current},
                               "Refresh evidence or explicitly request allow_changed.")
    text = _decode(content, path)
    # splitlines(True) preserves LF, CRLF, CR, and the final unterminated line.
    lines = text.splitlines(keepends=True)
    total = len(lines)
    if start_line > total and not (total == 0 and start_line == 1):
        raise ContinuityError("source_range_invalid", "Requested start line does not exist.",
                               {"path": path, "start_line": start_line, "total_lines": total})
    stop = min(total, start_line - 1 + line_count)

    def candidate(end: int) -> dict[str, Any]:
        return _with_size({"path": path, "start_line": start_line, "end_line": end,
                           "total_lines": total, "text": "".join(lines[start_line - 1:end]),
                           "truncated": end < total, "next_line": end + 1 if end < total else None,
                           "expected_sha256": expected, "current_sha256": current,
                           "freshness": freshness})

    minimum_end = start_line if total else 0
    complete = candidate(stop)
    if complete["bytes"] <= max_bytes:
        return complete
    minimum = candidate(minimum_end)
    if minimum["bytes"] > max_bytes:
        raise ContinuityError("budget_insufficient", "The first complete line and metadata exceed the byte budget.",
                               {"path": path, "max_bytes": max_bytes, "required_bytes": minimum["bytes"],
                                "start_line": start_line}, "Increase max_bytes; no line content was skipped.")
    result = minimum
    low, high = minimum_end + 1, stop
    while low <= high:
        middle = (low + high) // 2
        attempt = candidate(middle)
        if attempt["bytes"] <= max_bytes:
            result, low = attempt, middle + 1
        else:
            high = middle - 1
    return result


def discover_sources(root: Path, patterns: list[str], *, exclude: list[str] | None = None,
                     max_files: int = 1000) -> dict[str, Any]:
    """Expand explicit patterns without entering hidden/dependency dirs or symlinks.

    Deliberately excluded matches return paths=[] with reasons; a physically
    unmatched pattern raises source_pattern_no_match. A literal directory is
    an error; directories selected by a glob are reported as not_file.
    """
    root = _canonical_root(root)
    _positive_int(max_files, "max_files", 1000)
    if not isinstance(patterns, list) or not patterns or len(patterns) > 1000:
        raise ContinuityError("invalid_request", "Supply 1 to 1000 explicit source patterns.")
    patterns = [_relative_path(pattern, pattern=True) for pattern in patterns]
    if exclude is None:
        exclude = []
    if not isinstance(exclude, list) or len(exclude) > 1000:
        raise ContinuityError("invalid_request", "exclude must be a list of at most 1000 patterns.")
    exclude = [_relative_path(pattern, pattern=True) for pattern in exclude]
    selected: set[str] = set()
    excluded: dict[str, str] = {}
    visited = 0

    def exclusion(path: str, is_directory: bool) -> str | None:
        parts = path.split("/")
        if any(part.startswith(".") for part in parts):
            return "hidden_path"
        directory_parts = parts if is_directory else parts[:-1]
        if any(part in DEFAULT_EXCLUDED_DIRS for part in directory_parts):
            return "dependency_build_or_cache_directory"
        if any(_matches_pattern(path, pattern) for pattern in exclude):
            return "explicit_exclusion"
        return None

    def expand(directory: int, prefix: str, parts: list[str], literal: bool) -> bool:
        nonlocal visited
        if prefix.count("/") >= 255:
            raise ContinuityError("source_discovery_limit", "Discovery exceeds the supported source path depth.",
                                   {"max_components": 256})
        if not parts:
            if literal:
                raise ContinuityError("source_not_file", "A source pattern names a directory.", {"path": prefix})
            excluded.setdefault(prefix, "not_file")
            return True
        segment, rest = parts[0], parts[1:]
        found = False
        if segment == "**" and rest:
            found = expand(directory, prefix, rest, False)
        names = []
        with os.scandir(directory) as entries:
            for entry in entries:
                visited += 1
                if visited > 100_000:
                    raise ContinuityError("source_discovery_limit", "Discovery exceeded its bounded entry scan.",
                                           {"max_entries": 100_000})
                names.append(entry.name)
        names.sort()
        for name in names:
            if segment != "**" and not fnmatch.fnmatchcase(name, segment):
                continue
            path = f"{prefix}/{name}" if prefix else name
            info = os.stat(name, dir_fd=directory, follow_symlinks=False)
            is_directory = stat.S_ISDIR(info.st_mode)
            reason = exclusion(path, is_directory)
            if reason:
                excluded[path] = reason
                found = True
                continue
            if stat.S_ISLNK(info.st_mode):
                raise ContinuityError("source_symlink", "Source patterns cannot select or traverse symlinks.", {"path": path})
            if is_directory:
                if rest or segment == "**":
                    child = os.open(name, _DIRECTORY_FLAGS, dir_fd=directory)
                    try:
                        found = expand(child, path, parts if segment == "**" else rest, literal) or found
                    finally:
                        os.close(child)
                else:
                    if literal:
                        raise ContinuityError("source_not_file", "A source pattern names a directory.", {"path": path})
                    excluded.setdefault(path, "not_file")
                    found = True
            elif not rest:
                found = True
                if stat.S_ISREG(info.st_mode):
                    selected.add(path)
                    if len(selected) > max_files:
                        raise ContinuityError("source_file_limit", "Source selection exceeds max_files.",
                                               {"max_files": max_files})
                else:
                    if literal:
                        raise ContinuityError("source_not_file", "Source must be a regular file.", {"path": path})
                    excluded.setdefault(path, "not_file")
        return found

    try:
        directory = os.open(root, _DIRECTORY_FLAGS)
        try:
            for pattern in patterns:
                literal = not any(char in pattern for char in "*?[")
                if not expand(directory, "", pattern.split("/"), literal):
                    raise ContinuityError("source_pattern_no_match", "Source pattern did not match.", {"pattern": pattern})
        finally:
            os.close(directory)
    except OSError as error:
        raise ContinuityError("source_discovery_failed", "Source tree changed or could not be inspected.",
                               {"errno": error.errno}) from error
    return {"paths": sorted(selected),
            "excluded": [{"path": path, "reason": reason} for path, reason in sorted(excluded.items())]}


def _matches_pattern(path: str, pattern: str) -> bool:
    """Match exclusions with the same slash-aware '**' rules as discovery."""
    names, parts = path.split("/"), pattern.split("/")

    @lru_cache(maxsize=None)
    def match(name_index: int, pattern_index: int) -> bool:
        if pattern_index == len(parts):
            return name_index == len(names)
        if parts[pattern_index] == "**":
            return match(name_index, pattern_index + 1) or (
                name_index < len(names) and match(name_index + 1, pattern_index))
        return (name_index < len(names) and fnmatch.fnmatchcase(names[name_index], parts[pattern_index])
                and match(name_index + 1, pattern_index + 1))

    return match(0, 0)
