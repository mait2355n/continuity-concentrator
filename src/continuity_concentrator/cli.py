from __future__ import annotations

import argparse
import json
import os
import stat
import sys
from pathlib import Path
from typing import Any

import yaml
from jsonschema import Draft202012Validator

from continuity_concentrator import __version__
from continuity_concentrator.paths import PROJECT_ROOT, SCHEMAS_DIR
from continuity_concentrator.v1_cli import V1_COMMANDS, add_parsers

from continuity_concentrator.reference_resolver import (
    DEFAULT_DEPTH,
    DEFAULT_FIELDS,
    DEFAULT_ITEM_LIMIT,
    DEFAULT_RESULT_LIMIT,
    SOURCE_DIR_BY_FAMILY,
    build_reference_resolution_response,
)


BATCH_SCHEMA = SCHEMAS_DIR / "continuity-folio-batch-v0.schema.json"
ATLAS_SCHEMA = SCHEMAS_DIR / "continuity-atlas-v0.schema.json"
FOLIO_SCHEMA = SCHEMAS_DIR / "continuity-folio-v0.schema.json"
NAMING_SCHEMA = SCHEMAS_DIR / "continuity-naming-v0.schema.json"
GENERATION_RESULT_SCHEMA = SCHEMAS_DIR / "continuity-folio-generation-result-v0.schema.json"
CLI_ERROR_SCHEMA = SCHEMAS_DIR / "continuity-cli-error-v0.schema.json"

NAMING_CONTRACT: dict[str, Any] = {
    "schema_version": "continuity-naming/v0",
    "system": {
        "term": "Continuity Concentrator",
        "description": "Continuity support system for concentrating recovery context.",
    },
    "collection": {
        "term": "Continuity Atlas",
        "japanese": "継続図譜",
        "schema_version": "continuity-atlas/v0",
        "description": "Whole generated documentation set for a bounded project, system, or work area.",
    },
    "item": {
        "term": "Continuity Folio",
        "japanese": "継続箋",
        "schema_version": "continuity-folio/v0",
        "description": "One generated or attached continuity document for a target artifact or work unit.",
    },
    "batch": {
        "term": "Folio Batch",
        "japanese": "継続束",
        "schema_version": "continuity-folio-batch/v0",
        "description": "Bulk input or output unit for creating many folios and one atlas.",
    },
}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="continuity-concentrator")
    parser.add_argument("--version", action="version", version="%(prog)s " + __version__)
    subparsers = parser.add_subparsers(dest="command", required=True)
    add_parsers(subparsers)

    subparsers.add_parser("names", help="print the Atlas/Folio naming contract as JSON")

    create = subparsers.add_parser("create-folios", help="create an atlas and folios from a batch YAML")
    create.add_argument("--batch", required=True, type=Path, help="continuity-folio-batch/v0 YAML input")
    create.add_argument("--output-dir", required=True, type=Path, help="directory to receive atlas.yaml and folios/")
    create.add_argument("--force", action="store_true", help="overwrite existing generated files in output-dir")

    resolve = subparsers.add_parser(
        "resolve-refs",
        help="resolve repo-local entity ids, compact refs, or short handles as bounded JSON",
    )
    resolve.add_argument("refs", nargs="+", help="raw entity_id, label・entity_id, or tool-issued @handle")
    resolve.add_argument(
        "--include",
        action="append",
        choices=tuple(SOURCE_DIR_BY_FAMILY),
        help="repo-local source family to include; repeat to select more than one",
    )
    resolve.add_argument(
        "--field",
        dest="fields",
        action="append",
        help="virtual or dotted source field to project; repeat for multiple fields",
    )
    resolve.add_argument("--depth", type=int, default=DEFAULT_DEPTH, help="nested projection depth, 0-4")
    resolve.add_argument(
        "--item-limit",
        type=int,
        default=DEFAULT_ITEM_LIMIT,
        help="maximum members projected from each selected container, 1-50",
    )
    resolve.add_argument(
        "--limit",
        type=int,
        default=DEFAULT_RESULT_LIMIT,
        help="maximum number of requested references, 1-100; excess is rejected",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command in V1_COMMANDS:
        from continuity_concentrator.v1_cli import run
        return run(args)

    try:
        if args.command == "names":
            print(json.dumps(NAMING_CONTRACT, ensure_ascii=False, indent=2))
            return 0
        if args.command == "create-folios":
            summary = create_folios_from_batch(args.batch, args.output_dir, force=args.force)
            print(json.dumps(summary, ensure_ascii=False, indent=2))
            return 0
        if args.command == "resolve-refs":
            request = {
                "schema_version": "continuity-reference-resolution-request/v0",
                "tool": "resolve_references",
                "refs": args.refs,
                "source_scope": {
                    "mode": "repo_local",
                    "include": args.include or list(SOURCE_DIR_BY_FAMILY),
                },
                "projection": {
                    "fields": args.fields or list(DEFAULT_FIELDS),
                    "depth": args.depth,
                    "item_limit": args.item_limit,
                },
                "constraints": {"result_limit": args.limit},
            }
            response = build_reference_resolution_response(request)
            output = json.dumps(response, ensure_ascii=False, indent=2)
            if not response["ok"]:
                print(output, file=sys.stderr)
                return 1
            print(output)
            data = response.get("data")
            if isinstance(data, dict) and data.get("resolution_status") == "complete":
                return 0
            return 3
    except (OSError, ValueError, yaml.YAMLError, RecursionError) as error:
        print(
            json.dumps(
                {
                    "ok": False,
                    "schema_version": "continuity-cli-error/v0",
                    "error": {
                        "code": "continuity_cli_error",
                        "message": str(error),
                        "detail": {"exception_type": error.__class__.__name__},
                        "hint": "Check command arguments, input schema, output path, and --force when files already exist.",
                    },
                },
                ensure_ascii=False,
            ),
            file=sys.stderr,
        )
        return 1

    parser.error(f"unknown command {args.command!r}")
    return 2


def create_folios_from_batch(batch_path: Path, output_dir: Path, *, force: bool = False) -> dict[str, Any]:
    batch = load_yaml_mapping(batch_path)
    validate_mapping(batch, BATCH_SCHEMA)
    slugs = [target["slug"] for target in batch["targets"]]
    if len(set(slugs)) != len(slugs):
        raise ValueError("duplicate target slug; each folio needs a distinct output filename")
    source_batch_ref = display_ref(batch_path)
    atlas, folios = build_atlas_and_folios(batch, source_batch_ref=source_batch_ref)
    validate_mapping(atlas, ATLAS_SCHEMA)
    for folio in folios:
        validate_mapping(folio["payload"], FOLIO_SCHEMA)

    atlas_path = output_dir / "atlas.yaml"
    folio_dir = output_dir / "folios"
    output_dir.mkdir(parents=True, exist_ok=True)
    # The explicitly selected root may be an alias. Resolve it once, then
    # anchor descendant access to directory descriptors without following links.
    directory_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    root_fd = os.open(output_dir.resolve(strict=True), directory_flags)
    folio_fd = None
    try:
        try:
            os.mkdir("folios", dir_fd=root_fd)
        except FileExistsError:
            pass
        folio_fd = os.open("folios", directory_flags, dir_fd=root_fd)
        planned = [(atlas_path, root_fd), *((folio_dir / folio["filename"], folio_fd) for folio in folios)]
        existing = []
        for path, directory_fd in planned:
            try:
                entry = os.stat(path.name, dir_fd=directory_fd, follow_symlinks=False)
            except FileNotFoundError:
                continue
            if not stat.S_ISREG(entry.st_mode):
                raise ValueError(f"output must be a regular file, never a symlink: {path}")
            existing.append(path)
        if existing and not force:
            rendered = ", ".join(str(path) for path in existing)
            raise ValueError(f"output files already exist; pass --force to overwrite: {rendered}")

        write_yaml(atlas_path, atlas, directory_fd=root_fd, force=force)
        written = [str(atlas_path)]
        for folio in folios:
            path = folio_dir / folio["filename"]
            write_yaml(path, folio["payload"], directory_fd=folio_fd, force=force)
            written.append(str(path))
    finally:
        if folio_fd is not None:
            os.close(folio_fd)
        os.close(root_fd)

    return {
        "ok": True,
        "schema_version": "continuity-folio-generation-result/v0",
        "atlas_ref": str(atlas_path),
        "folio_refs": [str(folio_dir / folio["filename"]) for folio in folios],
        "written": written,
        "target_count": len(folios),
    }


def build_atlas_and_folios(batch: dict[str, Any], *, source_batch_ref: str) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    generated_at = batch["generated_at"]
    atlas_input = batch["atlas"]
    defaults = batch["defaults"]
    folio_refs = [f"folios/{target['slug']}.folio.yaml" for target in batch["targets"]]
    atlas = {
        "schema_version": "continuity-atlas/v0",
        "id": atlas_input["id"],
        "title": atlas_input["title"],
        "status": defaults["status"],
        "generated_at": generated_at,
        "purpose": atlas_input["purpose"],
        "scope": atlas_input["scope"],
        "record_surface": atlas_input["record_surface"],
        "folio_refs": folio_refs,
        "source_batch_ref": source_batch_ref,
    }

    folios = []
    for target in batch["targets"]:
        payload = {
            "schema_version": "continuity-folio/v0",
            "id": target["id"],
            "title": target["title"],
            "status": target.get("status", defaults["status"]),
            "generated_at": generated_at,
            "atlas_ref": atlas_input["id"],
            "target": target["target"],
            "record_surface": target["record_surface"],
            "attachments": target["attachments"],
            "freshness": target.get("freshness", defaults["freshness"]),
            "generation": {
                "mode": "batch",
                "source_batch_ref": source_batch_ref,
                "review_status": "provisional",
            },
        }
        folios.append({"filename": f"{target['slug']}.folio.yaml", "payload": payload})
    return atlas, folios


def load_yaml_mapping(path: Path) -> dict[str, Any]:
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{path} did not load as a mapping")
    return data


def validate_mapping(payload: dict[str, Any], schema_path: Path) -> None:
    schema = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)
    errors = sorted(validator.iter_errors(payload), key=lambda error: list(error.path))
    if errors:
        messages = [
            f"{'/'.join(map(str, error.path)) or '<root>'}: {error.message}"
            for error in errors
        ]
        raise ValueError(f"{schema_path.name} validation failed: {messages}")


def write_yaml(path: Path, payload: dict[str, Any], *, directory_fd: int, force: bool) -> None:
    text = yaml.safe_dump(payload, sort_keys=False, allow_unicode=True)
    # O_EXCL makes non-overwrite effective at creation, not just at preflight.
    # Delay truncation until the opened object is known to be a regular file.
    flags = os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK
    if not force:
        flags |= os.O_EXCL
    descriptor = os.open(path.name, flags, 0o666, dir_fd=directory_fd)
    try:
        entry = os.fstat(descriptor)
        if not stat.S_ISREG(entry.st_mode):
            raise ValueError(f"output must be a regular file: {path}")
        if force:
            if entry.st_nlink > 1:
                raise ValueError(f"refusing to overwrite a hardlinked output file: {path}")
            os.ftruncate(descriptor, 0)
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            descriptor = None
            stream.write(text)
    finally:
        if descriptor is not None:
            os.close(descriptor)


def display_ref(path: Path) -> str:
    resolved = path.resolve()
    try:
        return resolved.relative_to(PROJECT_ROOT).as_posix()
    except ValueError:
        return str(resolved)


if __name__ == "__main__":
    raise SystemExit(main())
