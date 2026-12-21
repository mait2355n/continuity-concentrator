"""CLI adapters for the operational register; legacy commands remain in cli.py."""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import sys
import tempfile

import yaml


V1_COMMANDS = {"guide", "dependents", "note", "init", "project-add", "projects", "capture", "update", "ingest", "search", "source-changes", "bundle", "resolve", "read", "history", "check", "export", "import", "relocate", "request", "migrate-v0",
               "code-note-init", "code-note-read", "code-note-sync", "resume-consultation", "demo"}


def add_parsers(subparsers: argparse._SubParsersAction) -> None:
    for name in sorted(V1_COMMANDS):
        if name == "guide":
            parser = subparsers.add_parser(name, help="suggest Work Vocabulary terms locally without a store")
            content = parser.add_mutually_exclusive_group(required=True)
            content.add_argument("--text", help="literal context")
            content.add_argument("--term", help="an exact Japanese term or vocabulary key")
            content.add_argument("--file", help="plain UTF-8 text, or - for stdin")
            parser.add_argument("--limit", type=int, default=3, help="maximum suggestions (1-5)")
            parser.add_argument("--max-bytes", type=int, default=32768)
            continue
        if name == "demo":
            parser = subparsers.add_parser(name, help="try the bundled open question without a store")
            parser.add_argument("--guide", action="store_true", help="include advisory vocabulary")
            continue
        if name == "resume-consultation":
            parser = subparsers.add_parser(name, help="preview one open consultation from JSON without a store")
            parser.add_argument("--project", dest="project_id", required=True)
            parser.add_argument("--topic", required=True)
            parser.add_argument("--guide", action="store_true", help="include advisory vocabulary")
            parser.add_argument("--file", required=True, help="explicit JSON input or - for stdin")
            parser.add_argument("--max-bytes", type=int, default=32768)
            continue
        parser = subparsers.add_parser(name, help=f"v1 continuity register: {name}")
        parser.add_argument("--store", type=Path, default=None, help="explicit register directory; defaults to CONTINUITY_STORE")
        if name in {"dependents", "note", "project-add", "capture", "update", "ingest", "search", "source-changes", "bundle", "resolve", "read", "history", "check", "relocate", "migrate-v0", "code-note-init", "code-note-read", "code-note-sync"}:
            parser.add_argument("--project", dest="project_id", required=True)
        if name in {"code-note-init", "code-note-read", "code-note-sync"}:
            parser.add_argument("--path", required=True, help="project-relative code file; companion is FILE.cc.md")
        if name == "code-note-sync":
            parser.add_argument("--expect", dest="expected_revision", type=int, required=True,
                                help="observed record revision; 0 for a new identity")
            parser.add_argument("--expected-note-sha256", required=True)
            parser.add_argument("--expected-source-sha256", required=True)
        if name == "project-add":
            parser.add_argument("--root", required=True)
            parser.add_argument("--label")
        if name in {"capture", "update", "import", "request"}:
            parser.add_argument("--file", required=True, help="JSON/YAML input or - for stdin")
        if name == "note":
            content = parser.add_mutually_exclusive_group(required=True)
            content.add_argument("--text", help="literal text of a new draft note")
            content.add_argument("--file", help="plain UTF-8 file, or - for stdin (no JSON/YAML parsing)")
            parser.add_argument("--author", default="unspecified")
            parser.add_argument("--label", default="メモ")
            parser.add_argument("--scope", default="")
        if name == "capture":
            parser.add_argument("--expect", dest="expected_revision", type=int)
            parser.add_argument("--refresh-evidence", action="store_true")
            parser.add_argument("--refresh-relations", action="store_true")
        if name == "update":
            parser.add_argument("ref")
            parser.add_argument("--expect", dest="expected_revision", type=int, required=True)
            parser.add_argument("--refresh-evidence", action="store_true")
            parser.add_argument("--expected-sources", dest="expected_sources_file", help="JSON/YAML map of every evidence path to its observed SHA256")
        if name == "ingest":
            parser.add_argument("--include", dest="patterns", action="append", required=True, help="explicit relative file or glob; repeat to combine")
            parser.add_argument("--exclude", action="append")
            parser.add_argument("--max-files", type=int, default=1000)
            parser.add_argument("--max-file-bytes", type=int, default=1048576)
            parser.add_argument("--dry-run", action="store_true")
        if name == "migrate-v0":
            parser.add_argument("--include", dest="patterns", action="append", required=True)
            parser.add_argument("--scope", required=True)
            parser.add_argument("--dry-run", action="store_true")
        if name in {"search", "bundle"}:
            parser.add_argument("--query", default="")
            parser.add_argument("--scope", default="")
        if name == "search":
            parser.add_argument("--kind", dest="kinds", action="append")
            parser.add_argument("--limit", type=int, default=20)
            parser.add_argument("--view", choices=("surface", "index"), default="surface")
        if name == "bundle":
            parser.add_argument("--task", required=True)
            parser.add_argument("--guide", action="store_true", help="include advisory vocabulary")
            parser.add_argument("--ref", dest="refs", action="append")
            parser.add_argument("--require-kind", dest="required_kinds", action="append")
        if name == "resolve":
            parser.add_argument("refs", nargs="+")
            parser.add_argument("--field", dest="fields", action="append")
        if name == "source-changes":
            parser.add_argument("refs", nargs="+")
            parser.add_argument("--path", dest="paths", action="append")
            parser.add_argument("--context-lines", type=int, default=3)
        if name == "dependents":
            parser.add_argument("--depth", type=int, help="limit reverse lookup to this many hops (1-1000)")
        if name in {"dependents", "read", "history"}:
            parser.add_argument("ref")
        if name == "read":
            parser.add_argument("--evidence-index", type=int)
            parser.add_argument("--revision", type=int)
            parser.add_argument("--start-line", type=int, default=1)
            parser.add_argument("--line-count", type=int, default=40)
            parser.add_argument("--allow-changed", action="store_true")
            parser.add_argument("--body", dest="body_only", action="store_true")
            parser.add_argument("--stored-source", action="store_true")
        if name in {"dependents", "search", "source-changes", "bundle", "resolve", "read", "history", "code-note-read"}:
            parser.add_argument("--max-bytes", type=int, default=32768)
        if name == "export":
            parser.add_argument("--output", type=Path)
        if name == "relocate":
            parser.add_argument("--new-root")
            parser.add_argument("--expected-root")
            parser.add_argument("--ref")
            parser.add_argument("--new-path")
            parser.add_argument("--expect", dest="expected_revision", type=int)
        if name == "request":
            parser.add_argument("--operation", required=True, help="v1 operation name for structured batch/advanced arguments")


INPUT_LIMIT = 16 * 1024 * 1024


def _read_bytes(stream) -> str:
    raw = bytearray()
    while len(raw) <= INPUT_LIMIT:
        chunk = stream.read(min(65536, INPUT_LIMIT + 1 - len(raw)))
        if not chunk:
            return raw.decode("utf-8")
        raw.extend(chunk)
    raise ValueError("Input exceeds 16 MiB.")


def _input_text(path: str) -> str:
    if path == "-":
        stream = getattr(sys.stdin, "buffer", None)
        if stream is not None:
            return _read_bytes(stream)
        # Support text-only callers, including StringIO.
        text = sys.stdin.read(INPUT_LIMIT + 1)
        if len(text.encode("utf-8")) > INPUT_LIMIT:
            raise ValueError("Input exceeds 16 MiB.")
        return text
    with Path(path).open("rb") as stream:
        return _read_bytes(stream)


def _unique(pairs):
    values = dict(pairs)
    if len(values) != len(pairs):
        raise ValueError("Duplicate JSON key.")
    return values


def _input(path: str):
    text = _input_text(path)
    # YAML treats some Unicode separators and escaped surrogate pairs
    # differently. Preserve valid JSON exactly, including author names.
    try:
        value = json.loads(text, object_pairs_hook=_unique)
    except json.JSONDecodeError:
        value = yaml.safe_load(text)
    _validate_json_input(value)
    return value


def _validate_json_input(value) -> None:
    """Check YAML's value graph without expanding repeated aliases as JSON."""
    active, complete = set(), set()
    stack = [(value, False)]
    while stack:
        item, leaving = stack.pop()
        if isinstance(item, (dict, list)):
            marker = id(item)
            if leaving:
                active.remove(marker)
                complete.add(marker)
                continue
            if marker in active:
                raise ValueError("Input must not contain recursive aliases.")
            if marker in complete:
                continue
            active.add(marker)
            stack.append((item, True))
            if isinstance(item, dict):
                for key in item:
                    if not isinstance(key, str):
                        raise ValueError("Input object keys must be strings.")
                    key.encode("utf-8")
                stack.extend((child, False) for child in item.values())
            else:
                stack.extend((child, False) for child in item)
        elif isinstance(item, str):
            item.encode("utf-8")
        elif item is None or type(item) in (bool, int):
            continue
        elif type(item) is float and math.isfinite(item):
            continue
        else:
            raise ValueError("Input must contain finite JSON-compatible UTF-8 values.")


def _write_new(path: Path, content: str) -> None:
    """Publish complete bytes without overwriting an existing output."""
    path = path.absolute()
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temp = tempfile.mkstemp(prefix=".continuity-export-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as stream:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
        os.link(temp, path)
    finally:
        os.unlink(temp)


def _backup_input(path: str):
    # An export can grow with revision history. The restore path must read our
    # own complete JSON backups, not inherit the authored-document size cap.
    if path == "-":
        raw = getattr(sys.stdin, "buffer", sys.stdin).read()
        text = raw.decode("utf-8") if isinstance(raw, bytes) else raw
    else:
        text = Path(path).read_text(encoding="utf-8")
    value = json.loads(text, object_pairs_hook=_unique)
    _validate_json_input(value)
    return value


def _consultation(args: argparse.Namespace) -> dict:
    from .consultation import consultation_response
    from .paths import EXAMPLES_DIR
    from .service import envelope

    try:
        if args.command == "demo":
            values = {"project_id": "demo", "topic_id": "map"}
            path = str(EXAMPLES_DIR / "consultation.json")
        else:
            values = {"project_id": args.project_id, "topic_id": args.topic, "max_bytes": args.max_bytes}
            path = args.file
        return consultation_response({**values, "document": _input_text(path), "guide": args.guide})
    except (OSError, ValueError) as exc:
        return envelope("resume_consultation", error={
            "code": "input_or_output_error", "message": str(exc),
            "detail": {"exception_type": type(exc).__name__},
            "hint": "Check the UTF-8 JSON input and its size.",
        })


def _emit(response: dict) -> int:
    """Use the same UTF-8 bytes for every v1 result, including after a commit."""
    from .records import canonical_json

    line = canonical_json(response) + "\n"
    output = getattr(sys.stdout, "buffer", None)
    if output is None:
        sys.stdout.write(line)
    else:
        output.write(line.encode("utf-8"))
    return 0 if response["ok"] else 1


def run(args: argparse.Namespace) -> int:
    from .records import canonical_json
    from .service import envelope, invoke

    operation = args.command
    if operation in {"resume-consultation", "demo"}:
        return _emit(_consultation(args))
    values = vars(args).copy()
    values.pop("command")
    store = values.pop("store", None) or os.environ.get("CONTINUITY_STORE")
    try:
        if operation == "guide":
            path = values.pop("file")
            if path is not None:
                values["text"] = _input_text(path)
            return _emit(invoke(None, operation, {k: v for k, v in values.items() if v is not None}))
        if not store:
            raise ValueError("Pass --store or set CONTINUITY_STORE to an explicit register directory.")
        output = values.pop("output", None)
        if operation == "note":
            path = values.pop("file")
            if path is not None:
                values["text"] = _input_text(path)
        elif operation == "capture":
            values["record"] = _input(values.pop("file"))
        elif operation == "update":
            values["patch"] = _input(values.pop("file"))
            hashes_file = values.pop("expected_sources_file")
            if hashes_file is not None:
                if hashes_file == "-":
                    raise ValueError("Use a file for --expected-sources; stdin is reserved for the patch.")
                values["expected_source_hashes"] = _input(hashes_file)
        elif operation == "import":
            operation = "restore"
            backup = _backup_input(values.pop("file"))
            if isinstance(backup, dict) and backup.get("schema_version") == "continuity-result/v1" and backup.get("ok"):
                if "data" not in backup:
                    raise ValueError("Export result envelope is missing data.")
                backup = backup["data"]
            values["backup"] = backup
        elif operation == "request":
            operation = values.pop("operation")
            values = _input(values.pop("file"))
        response = invoke(store, operation, values)
        if output and response["ok"]:
            content = canonical_json(response["data"]) + "\n"
            _write_new(output, content)
            response = envelope("export", {"path": str(output.absolute()), "bytes": len(content.encode("utf-8")),
                                             "sha256": hashlib.sha256(content.encode("utf-8")).hexdigest()})
    except (OSError, ValueError, TypeError, yaml.YAMLError, RecursionError) as exc:
        response = envelope(operation, error={"code": "input_or_output_error", "message": str(exc),
                                               "detail": {"exception_type": type(exc).__name__},
                                               "hint": "Check the explicit store, input and output file; existing exports are never overwritten."})
    return _emit(response)
