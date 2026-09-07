# OKF Export Profile

Status: design brief for a future implementation.

This document defines how Continuity Concentrator should export its continuity
records as an Open Knowledge Format style bundle. OKF is useful here as a
human- and agent-readable interchange surface. It must not replace the
versioned Continuity records that already preserve continuity semantics.

## Audience

This brief is for the next implementer who adds a CLI, schemas, fixtures, or
tests for OKF export. It is also for reviewers deciding whether OKF adoption
keeps the continuity boundary intact.

## Decision

Use OKF as an export and reading profile, not as the source of truth.

- Continuity Atlas, Folio, Fragment, Relation, View, Manifest, and Debt records
  remain the canonical continuity artifacts.
- OKF output is generated from those canonical artifacts.
- OKF output is provisional unless a later review process promotes it.
- OKF output must preserve uncertainty, stale state, inferred claims, read
  elision conditions, and detail refs instead of hiding them in prose.

The profile name for this repository is:

```yaml
schema_version: continuity-okf-profile/v0
```

## Non-Goals

- Do not replace `continuity-atlas/v0` or `continuity-folio/v0`.
- Do not define a global Codex memory format.
- Do not claim full OKF standard conformance while OKF itself is still a young
  draft and this repository defines a local profile.
- Do not automatically promote generated OKF files into source examples.
- Do not import arbitrary external documents or scan historical projects in v0.
- Do not make OKF export an audit approval, management decision, or human
  acceptance record.

## Source Boundary

The exporter may read:

- reviewed source examples under `examples/`.
- continuity schemas under `docs/schemas/`.
- selected generated artifacts under `var/generated/continuity/` when the
  caller explicitly provides them.
- docs that are already named in a selected Atlas, Folio, Bundle, Manifest, or
  View.

The exporter must not read:

- general chat history.
- Chronicle, Gmail, browser history, Discord, or other external sources.
- unrelated repositories.
- private cross-repository material unless a future adapter explicitly
  authorizes it.

## Future Command Surface

The narrow first command should be:

```sh
uv run --python 3.13 continuity-concentrator export-okf \
  --atlas examples/atlases/continuity-concentrator.atlas.yaml \
  --output-dir var/generated/okf/continuity-concentrator
```

Optional future inputs can include:

- `--folio <path>` for exporting one folio and its local refs.
- `--bundle <path>` for exporting a task-time bundle.
- `--force` for replacing existing generated output.

The default must refuse overwrite, matching `create-folios`.

## Repository Profile

This profile is local to this repository. It is not a global convention. The
following YAML block is the complete repository profile for v0.

```yaml
profile_schema_version: continuity-okf-profile/v0
repository_id: continuity-concentrator
internal_domain: repository-local OKF export only
global_policy: false
public_surfaces:
  - cli: continuity-concentrator export-okf
  - generated_markdown: index.md, log.md, folios/*.md
  - structured_output: continuity-okf-export-result/v0
commands:
  - export-okf
output_shapes:
  - continuity-okf-export-result/v0
  - continuity-okf-profile/v0 frontmatter
exceptions:
  - generated OKF output may be deleted without source changes
  - no MCP tool is defined for OKF export in v0
non_goals:
  - automatic promotion
  - global memory format
  - audit approval
  - management decision
```

Any future MCP or plugin surface must update this profile instead of silently
reusing the CLI contract.

## CLI Streams And Exit Codes

The future command should use the existing CLI style:

- stdout: one JSON result envelope on success.
- stderr: one versioned JSON CLI error envelope on handled failure.
- exit code `0`: export completed and result JSON was written to stdout.
- exit code `1`: source validation, overwrite refusal, path safety, or render
  failure was handled and written to stderr.
- exit code `2`: command usage is invalid.

Do not print progress prose to stdout. If progress output becomes necessary,
write it to stderr behind an explicit verbose flag.

## Output Tree

The first implementation should write only under the selected output directory:

```text
<output-dir>/
  index.md
  log.md
  folios/
    <slug>.md
```

`index.md` is the bundle entry point. `log.md` records generation and source
refs. Each file under `folios/` is one OKF concept document generated from a
Continuity Folio or another explicitly selected continuity record.

The exporter must not mutate source docs, examples, schemas, runtime
configuration, MCP registration, plugin registration, or the selected Atlas and
Folio records.

## Frontmatter Profile

Every generated OKF Markdown file must have YAML frontmatter.

Minimum frontmatter for `index.md`:

```yaml
---
type: ContinuityAtlas
title: Continuity Concentrator Prototype Atlas
schema_version: continuity-okf-profile/v0
source_schema_version: continuity-atlas/v0
continuity_id: atlas.continuity-concentrator.prototype
status: draft
freshness_status: current
generated_from: examples/atlases/continuity-concentrator.atlas.yaml
tags: [continuity, atlas, okf]
---
```

Minimum frontmatter for a folio concept:

```yaml
---
type: ContinuityFolio
title: Continuity Concentrator Prototype Folio
schema_version: continuity-okf-profile/v0
source_schema_version: continuity-folio/v0
continuity_id: folio.continuity-concentrator.prototype
atlas_ref: atlas.continuity-concentrator.prototype
target_kind: repository
target_ref: /absolute/path/to/continuity-concentrator
status: draft
freshness_status: current
read_elision_status: partial
generated_from: examples/folios/continuity-concentrator-prototype.folio.yaml
tags: [continuity, folio, recovery]
---
```

Use plain strings and arrays only in v0. If nested frontmatter becomes
necessary, add a JSON Schema before implementing it.

## Body Sections

Each generated folio document should use these headings in this order:

```markdown
# <title>

## Context
## Current State
## Action
## Read Elision
## Detail Refs
## Attachments
## Freshness
## Missing
## Inferred
## Debt
## Source Record
```

Sections may say `None recorded.` when the source record has no value for that
category. Do not omit the section, because absence is ambiguous for readers and
agents.

## Type Mapping

Initial mapping:

| Continuity artifact | OKF type |
| --- | --- |
| `continuity-atlas/v0` | `ContinuityAtlas` |
| `continuity-folio/v0` | `ContinuityFolio` |
| `continuity-fragment/v0` | `ContinuityFragment` |
| `continuity-node/v0` | `ContinuityNode` |
| `continuity-relation/v0` | `ContinuityRelation` |
| `continuity-view/v0` | `ContinuityView` |
| `continuity-bundle/v0` | `ContinuityBundle` |
| `continuity-manifest/v0` | `ContinuityManifest` |
| debt records | `ContinuityDebt` |

Do not collapse these into generic `Note` or `Document` types. The type is how
the exported Markdown keeps enough continuity meaning for later recovery.

## Conversion Rules

- `record_surface.context` becomes `## Context`.
- `record_surface.current_state` becomes `## Current State`.
- `record_surface.action` becomes `## Action`.
- `record_surface.detail_refs` becomes `## Detail Refs`.
- `attachments` become `## Attachments` with kind, ref, and summary preserved.
- `freshness.last_checked` and `freshness.stale_when` become `## Freshness`.
- `missing`, `inferred`, and `debt` must remain separate sections when present.
- Relation refs should become Markdown links when a generated target file
  exists, and plain refs otherwise.
- File paths must be preserved as refs. Do not rewrite them into claims.
- Generated Markdown should prefer source wording over newly summarized claims.

## Read Elision Preservation

Read elision is a continuity contract, not decorative text.

An OKF export must show:

- whether shallow reading is safe.
- which work can proceed without detail reads.
- which actions require opening `detail_refs`.
- which refs caused escalation when known.

If the source has no read-elision field, the export must say that read elision
is unknown instead of assuming it is safe.

## Result Envelope

The future command should print a JSON result to stdout:

```json
{
  "schema_version": "continuity-okf-export-result/v0",
  "ok": true,
  "output_dir": "var/generated/okf/continuity-concentrator",
  "index_ref": "var/generated/okf/continuity-concentrator/index.md",
  "log_ref": "var/generated/okf/continuity-concentrator/log.md",
  "written": [
    "var/generated/okf/continuity-concentrator/index.md",
    "var/generated/okf/continuity-concentrator/log.md",
    "var/generated/okf/continuity-concentrator/folios/continuity-concentrator-prototype.md"
  ],
  "source_refs": [
    "examples/atlases/continuity-concentrator.atlas.yaml"
  ]
}
```

Field contract for `continuity-okf-export-result/v0`:

| Field | Type | Meaning |
| --- | --- | --- |
| `schema_version` | string | Must be `continuity-okf-export-result/v0`. |
| `ok` | boolean | True when files were written successfully. |
| `output_dir` | string | Selected output directory. |
| `index_ref` | string | Generated `index.md` path. |
| `log_ref` | string | Generated `log.md` path. |
| `written` | array of strings | Generated file paths. |
| `source_refs` | array of strings | Source Atlas, Folio, Bundle, or Manifest refs used. |

Handled failures should use the existing CLI error style until a dedicated
schema exists:

```json
{
  "schema_version": "continuity-cli-error/v0",
  "ok": false,
  "error": {
    "code": "continuity_cli_error",
    "message": "Output directory already contains generated OKF files.",
    "detail": "var/generated/okf/continuity-concentrator/index.md exists",
    "hint": "Use --force only after reviewing the existing generated output."
  }
}
```

No partial success envelope is defined in v0. If any required file cannot be
written, return failure and leave cleanup to the caller.

## Evidence And Time

Generated OKF files must keep evidence and uncertainty visible:

- timestamps use ISO 8601 strings with timezone offsets when generated by the
  exporter.
- `generated_from` names the source continuity record.
- `source_refs` in the result envelope names all source records used.
- inferred material stays in `## Inferred`.
- pending human decisions stay in `## Debt` or `## Missing`.
- stale conditions stay in `## Freshness`.
- source facts should not be rewritten as stronger claims.

The exporter may add `generated_at` to frontmatter only when the implementation
also records it in `log.md`.

## Shallow Recovery Surface

Every generated concept must expose the same shallow recovery surface as the
source continuity record:

```yaml
context: rendered in ## Context
current_state: rendered in ## Current State
action: rendered in ## Action
detail_refs: rendered in ## Detail Refs
```

These fields are not optional for generated folio concepts. If a non-folio
source lacks one of them, the exporter must render `Unknown in source record.`
instead of omitting the section.

## Implementation Steps

1. Add a small exporter module that loads Atlas and Folio YAML with the existing
   validation helpers.
2. Add slug generation that is deterministic and refuses path traversal.
3. Render `index.md`, `log.md`, and folio Markdown from validated source
   mappings.
4. Add `export-okf` to the repo-local CLI.
5. Add `continuity-okf-export-result/v0` schema.
6. Add examples under `examples/okf/` only after review, not as raw generated
   output.
7. Add tests for schema validation, no-overwrite behavior, source non-mutation,
   frontmatter fields, required body sections, and reference integrity.

## Verification Plan

Minimum tests for the implementation:

- exporting the example Atlas writes `index.md`, `log.md`, and one folio.
- generated Markdown contains required frontmatter fields.
- generated Markdown contains every required body section.
- existing examples and source records are unchanged after export.
- running without `--force` refuses to overwrite existing output.
- output JSON validates against `continuity-okf-export-result/v0`.
- invalid source Atlas/Folio input returns a versioned CLI error.
- refs in `detail_refs` and `attachments` are preserved literally.

Representative manual verification command:

```sh
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
```

Representative `export-okf` execution is not applicable until the command is
implemented. The first implementation must add a fixture or schema-backed CLI
test before treating the command as available.

## Rollback And Discard

OKF export output is generated working output. It may be deleted without
changing the source of truth.

Rollback for a failed implementation is:

1. Remove generated files under `var/generated/okf/`.
2. Leave source Atlas, Folio, schemas, examples, and docs untouched.
3. Re-run existing tests to confirm `create-folios` and `continuity_bundle`
   behavior did not change.

## Open Decisions

- Whether to add a dedicated `docs/schemas/continuity-okf-export-result-v0.schema.json`
  immediately or only when the command is implemented.
- Whether source examples should include reviewed OKF output under
  `examples/okf/`.
- Whether relation exports should remain plain Markdown links in v0 or add a
  separate relation index.
- Whether bundles and manifests should be exportable in the first slice or
  delayed until Atlas/Folio export is stable.

## Acceptance Criteria

The design is ready for implementation when:

- a reader can tell that OKF is an export profile, not the canonical store.
- a reader can implement the first command without inventing output layout.
- frontmatter and body sections preserve continuity-specific meaning.
- non-mutation, no-overwrite, and generated-output discard rules are explicit.
- the next implementation has clear tests and unresolved decisions.

## References

- `docs/boundary.md`
- `docs/atlas-and-folios.md`
- `docs/generated-artifact-lifecycle.md`
- `docs/bulk-documentation.md`
- GoogleCloudPlatform `knowledge-catalog/okf/SPEC.md`
