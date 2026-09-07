# Generated Artifact Lifecycle

Generated Continuity artifacts are provisional recovery surfaces.

They are useful because a task can need a bundle before a durable task-specific
bundle exists. They are dangerous because generated continuity text can look
more confirmed than it is.

## Storage

`continuity_bundle` may write generated artifacts only when the caller sets:

```yaml
output:
  detail: refs_only
  artifact_mode: generate_missing
```

The write location is:

```text
var/generated/continuity/
```

Generated artifacts are local working output. They are not source examples and
are not the durable truth layer.

The v0 write boundary is fail-closed:

- every generated-directory component must be a canonical directory under the repository; symbolic-link indirection is rejected.
- an existing bundle or manifest path is never overwritten.
- both schema-valid files are written to a same-filesystem staging directory before commit.
- the success response is schema-valid before staged files are committed.
- if manifest commit fails after the new bundle link, the new bundle link is removed.
- task-id slug normalization is still many-to-one; a collision stops with `generated_artifact_exists` rather than overwriting another task.

## Contract Surface

Repository profile and exception boundaries:

- profile schema_version: `continuity-generated-artifact-lifecycle/v0`.
- repository id: `continuity-concentrator`.
- public surfaces: MCP response refs, generated bundle records, generated manifest records.
- output shapes: `continuity-bundle-response/v0`, `continuity-bundle/v0`, and `continuity-manifest/v0`.
- repository-profile shape: profile schema_version, repository id, public surfaces, commands, output shapes, exceptions, and non-goals.
- exception boundaries: generated artifacts may be discarded; source examples, schemas, and docs must not be silently mutated.
- internal domain: this lifecycle policy applies only inside the `continuity-concentrator` repository and does not define global Codex behavior.
- `profile_schema_version`: `continuity-generated-artifact-lifecycle/v0`.
- `repository_id`: `continuity-concentrator`.
- `public_surfaces`: MCP response refs, generated bundle records, generated manifest records.
- `commands`: no user-facing promotion command in v0.
- `exceptions`: generated artifacts may be deleted without changing source examples.
- `non_goals`: automatic promotion, external source adapters, and human acceptance decisions.

Generated bundle artifacts use:

- `schema_version: continuity-bundle/v0`.
- schema source: `docs/schemas/continuity-bundle-v0.schema.json`.
- required shallow fields: `task`, `generated_at`, `sources.consulted`,
  `node_refs`, `relation_refs`, `view_refs`, `read_elision`, `missing`,
  `inferred`, `stale_candidates`, and `handoff.detail_refs`.
- field types: `task` is object; `generated_at` is string; refs are arrays of
  strings; `missing`, `inferred`, and `stale_candidates` are arrays of objects.

Generated manifest artifacts use:

- `schema_version: continuity-manifest/v0`.
- schema source: `docs/schemas/continuity-manifest-v0.schema.json`.
- required shallow fields: `task`, `context.current_state`,
  `context.action`, `context.detail_refs`, `consulted`, `missing`,
  `inferred`, `stale_candidates`, and `debt`.
- field types: `task` is string; `context` is object; refs are arrays of
  strings; `missing`, `inferred`, and `stale_candidates` are arrays of objects.

Generated atlas and folio artifacts use:

- `schema_version: continuity-atlas/v0` for the atlas manifest.
- `schema_version: continuity-folio/v0` for each attached folio.
- schema sources: `docs/schemas/continuity-atlas-v0.schema.json` and
  `docs/schemas/continuity-folio-v0.schema.json`.
- required shallow field: `record_surface` with `context`, `current_state`,
  `action`, and `detail_refs`.

Folio Batch input uses:

- `schema_version: continuity-folio-batch/v0`.
- schema source: `docs/schemas/continuity-folio-batch-v0.schema.json`.
- explicit targets; no automatic repository scan in v0.

The MCP response envelope remains `continuity-bundle-response/v0` with:

- `ok: true`, `data.bundle_ref`, `data.manifest_ref`, and `error: null` on success.
- `ok: false`, `error.code`, `error.message`, `error.detail`, and `error.hint` on failure.
- `meta.source_scope.mode: repo_local`.
- `data.read_elision` on success, so callers can decide whether opening
  `detail_refs` is mandatory before acting.
- `data.read_elision.active_escalation_refs` on success, so callers can see
  which selected refs caused deeper-read escalation.

No user-facing CLI is defined for promotion in v0. `continuity-concentrator`
can create atlas and folio files from an explicit batch, but promotion remains
manual. `continuity-concentrator-mcp` remains only an MCP stdio entrypoint.

## Recovery Surface

Generated artifacts must preserve a shallow recovery surface:

- `context` or `task`: what the artifact is about.
- `current_state`: what is known now, not a full history.
- `action` or `handoff.next_action`: the next review or continuation step.
- `detail_refs`: source files, evidence, or deeper context to read next.

Timestamps use ISO 8601 strings with timezone offsets. Inferred material stays
in `inferred`, missing material stays in `missing`, and unresolved follow-up
stays in `debt`.

Evidence fields should preserve source and uncertainty. Facts, inference, and
pending decision markers must remain separate:

- `evidence_source`: repo-local file path or selected continuity ref.
- `acquired_at`: ISO 8601 string with timezone when acquisition time is known.
- `evidence_kind`: `file`, `schema`, `test`, `mcp_response`, or `manual_review`.
- `inference_status`: `confirmed`, `inferred`, `pending_human_review`, or `stale`.
- `pending_decision`: boolean when a human decision is still required.
- pending decision markers: use `pending_decision: true` or an explicit
  `debt` entry when generated material requires human judgment.

## v0 Promotion Policy

v0 promotion is manual.

To promote a generated artifact:

1. Read the generated bundle and manifest.
2. Check every inferred claim against source files or user-confirmed evidence.
3. Replace generated wording with confirmed wording where possible.
4. Keep missing, inferred, stale, and debt fields if they still apply.
5. Move or rewrite the artifact into an intentional source location only after review.
6. Run the schema and reference-integrity tests.

No MCP tool or CLI may automatically promote generated artifacts in v0.

Verification command:

```sh
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
```

Representative fixtures and tests:

- request fixture: `examples/mcp/continuity_bundle.generate_missing.request.yaml`.
- folio batch fixture:
  `examples/folio-batches/continuity-concentrator.batch.yaml`.
- generated artifact test: `test_generate_missing_writes_task_artifacts_without_mutating_examples`.
- no-overwrite collision test: `test_generate_missing_refuses_slug_collision_without_overwrite`.
- generated path containment test: `test_generate_missing_rejects_generated_directory_symlink`.
- pair rollback test: `test_generate_missing_rolls_back_bundle_when_manifest_commit_fails`.
- response-before-commit test: `test_response_validation_failure_happens_before_generated_pair_commit`.
- folio generation test:
  `test_create_folios_writes_atlas_and_folios_without_mutating_examples`.
- response envelope schema: `docs/schemas/continuity-bundle-response-v0.schema.json`.
- bundle schema: `docs/schemas/continuity-bundle-v0.schema.json`.
- manifest schema: `docs/schemas/continuity-manifest-v0.schema.json`.
- atlas schema: `docs/schemas/continuity-atlas-v0.schema.json`.
- folio schema: `docs/schemas/continuity-folio-v0.schema.json`.

## Discard Policy

Generated artifacts may be deleted when:

- they were generated for a temporary task.
- a reviewed source artifact now exists for the same task.
- their target refs or source files changed enough to make them stale.

Deletion of generated artifacts must not delete or rewrite source examples,
schemas, docs, or fragment records.

## Source Boundary

Generated artifacts may cite:

- selected node, relation, view, debt, bundle, and manifest refs.
- docs and examples explicitly exposed through repo-local selection.
- missing or inferred claims produced by the generator.

Generated artifacts must not cite:

- general conversation history as source truth.
- Chronicle, Gmail, browser history, Discord, or other external sources.
- private or cross-repository material unless a future source adapter explicitly authorizes it.

## Remaining Work

Global MCP registration and skill deployment are separate from generated artifact
promotion. The present `generate_missing` mode writes only provisional bundle and
manifest pairs. A broader promotion or mutation tool needs a separate contract
and must not be inferred from this lifecycle.
