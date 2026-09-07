# Daily Development Use

Status: v0 everyday-use surface.

This document describes the first ordinary development surface for Continuity
Concentrator.

It supersedes the older assumption in `docs/repo-local-usage.md` that no
human-facing CLI exists. It does not supersede the runtime activation boundary:
global MCP registration and plugin installation still require an explicit
activation decision.

## Shallow Recovery Surface

- `context`: Continuity Concentrator now has a repo-local CLI for naming and
  bulk folio generation, in addition to the MCP selector whose default mode is non-writing.
- `current_state`: the CLI can print the Atlas/Folio naming contract and create
  atlas plus folio YAML files from an explicit batch input.
- `action`: use the CLI locally during development; read
  `docs/activation-decision.md` before changing Codex runtime state.
- `detail_refs`: `docs/atlas-and-folios.md`,
  `docs/bulk-documentation.md`, `docs/generated-artifact-lifecycle.md`,
  `docs/repo-local-usage.md`, and `docs/activation-decision.md`.

## Command Surface

From the repository root:

```sh
uv run --python 3.13 continuity-concentrator names
```

Generate a local atlas and folios from a batch file:

```sh
uv run --python 3.13 continuity-concentrator create-folios \
  --batch examples/folio-batches/continuity-concentrator.batch.yaml \
  --output-dir var/generated/continuity/atlas/continuity-concentrator
```

The command writes only under the requested output directory.

It does not:

- edit target repositories or target files.
- promote generated folios into `examples/`.
- register MCP servers.
- install plugins or skills.
- mark generated material accepted.

## Ordinary Workflow

Use this sequence during development:

1. Read the nearest atlas or folio for the target.
2. Continue without deeper reads only when the `record_surface` is enough and
   no escalation condition applies.
3. Open `detail_refs` when changing source behavior, schema, deployment,
   activation, publication, or any listed detail file.
4. When a target has no folio, add it to a Folio Batch and generate local
   output under `var/generated/continuity/atlas/`.
5. Promote or rewrite generated records only after review.

## Output Boundary

The CLI output is operational evidence, not a management decision.

- stdout: JSON summary for `names`, JSON generation summary for
  `create-folios`.
- stderr: parser errors, schema errors, filesystem errors, or usage errors.
- exit code `0`: command completed.
- exit code `1`: input validation, output write, or schema validation failure
  caught by the CLI.
- exit code `2`: argparse usage failure.

## Result Contracts

`continuity-concentrator names` success shape:

- schema source: `docs/schemas/continuity-naming-v0.schema.json`.
- `schema_version`: `continuity-naming/v0`.
- `system.term`: string, `Continuity Concentrator`.
- `collection.term`: string, `Continuity Atlas`.
- `collection.schema_version`: string, `continuity-atlas/v0`.
- `item.term`: string, `Continuity Folio`.
- `item.schema_version`: string, `continuity-folio/v0`.
- `batch.term`: string, `Folio Batch`.
- `batch.schema_version`: string, `continuity-folio-batch/v0`.

`continuity-concentrator create-folios` success shape:

- schema source:
  `docs/schemas/continuity-folio-generation-result-v0.schema.json`.
- `ok`: boolean, `true`.
- `schema_version`: `continuity-folio-generation-result/v0`.
- `atlas_ref`: string path to the written `atlas.yaml`.
- `folio_refs`: array of string paths.
- `written`: array of string paths.
- `target_count`: integer.

Failure shape for CLI-handled errors:

- schema source: `docs/schemas/continuity-cli-error-v0.schema.json`.
- `ok`: boolean, `false`.
- `schema_version`: `continuity-cli-error/v0`.
- `error.code`: `continuity_cli_error`.
- `error.message`: string.
- `error.detail.exception_type`: string.
- `error.hint`: string.

Parser failures use argparse's standard stderr text and exit code `2`.

Generated atlas and folio records must validate against:

- `docs/schemas/continuity-atlas-v0.schema.json`.
- `docs/schemas/continuity-folio-v0.schema.json`.

Batch input must validate against:

- `docs/schemas/continuity-folio-batch-v0.schema.json`.

## Stop Conditions

Stop and ask for an explicit decision before:

- global MCP registration.
- plugin or skill installation.
- writing into another repository by default.
- promoting generated folios as source truth.
- treating a folio as human acceptance or audit approval.
