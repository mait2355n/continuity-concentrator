# Prototype Acceptance Evidence

Status: human acceptance pending.

This document is the repo-local evidence surface for deciding whether the
current Continuity Concentrator prototype is ready for deliberate runtime
activation or further revision.

It does not accept the prototype on behalf of the user.

It does not run activation commands.

## Document Profile

Repository-profile shape: profile schema_version, repository id, public
surfaces, commands, output shapes, exceptions, and non-goals.

- `profile_schema_version`: `continuity-prototype-acceptance/v0`.
- `repository_id`: `continuity-concentrator`.
- `public_surfaces`: acceptance criteria, evidence mapping, residual risk,
  unresolved decisions, command evidence, and next action.
- `commands`: unittest discovery, plugin validator, `codex plugin list`,
  `codex mcp list --json`, and semantic-guard audits.
- `output_shapes`: command stdout/stderr/exit status, semantic-guard JSON
  audit envelopes, plugin validator line output, MCP
  `continuity-bundle-response/v0` with `data.read_elision`, and
  `continuity-reference-resolution-response/v0`.
- `exceptions`: this document does not create a human decision, install a
  plugin, create a marketplace entry, register global MCP, or promote generated
  artifacts.
- `non_goals`: silent runtime activation, broad source adapters, unreviewed MCP
  tools beyond `continuity_bundle` and `resolve_references`, final human
  acceptance, and permanent proof that future commands still pass.

Repository-profile internal domain: this profile applies only to the
`continuity-concentrator` repository.

Exception boundaries: command evidence is representative observed evidence from
this checkout. Re-run commands before changing runtime state.

## Acceptance Record Shape

Use this shape when recording a future human acceptance decision:

Schema source: this document, section `Acceptance Record Shape`.

Versioned field/type contract: `prototype-acceptance-record/v0`.

- `schema_version`: string, value `prototype-acceptance-record/v0`.
- `record_id`: string.
- `record_owner`: string, normally `human`.
- `acceptance_status`: one of `pending_review`, `accepted`,
  `request_revision`, `deferred`, or `rejected`.
- `prototype_scope`: string, value `repo_local_prototype`.
- `criteria`: array of objects with `id`, `status`, `evidence_refs`, and
  `notes`.
- `verification`: array of verification evidence objects.
- `unresolved_decisions`: array of decision refs.
- `residual_risk`: array of strings.
- `record_surface`: object with `context`, `current_state`, `action`, and
  `detail_refs`.
- `pending_decision`: boolean.
- `error`: null or object with `code`, `message`, `details`, and `hint`.

Do not set `acceptance_status: accepted` unless the human has actually accepted
the prototype after reviewing current evidence.

## Outcome Envelope

Acceptance record success shape:

- `schema_version`: `prototype-acceptance-record/v0`.
- `acceptance_status`: `accepted`, `request_revision`, `deferred`, or
  `rejected`.
- `pending_decision`: false.
- `error`: null.

Pending review shape:

- `schema_version`: `prototype-acceptance-record/v0`.
- `acceptance_status`: `pending_review`.
- `pending_decision`: true.
- `error`: null.

Failure shape:

- `schema_version`: `prototype-acceptance-record/v0`.
- `acceptance_status`: `pending_review` or `request_revision`.
- `pending_decision`: true.
- `error.code`: string.
- `error.message`: string.
- `error.details`: object or array.
- `error.hint`: string next action.

## Evidence And Uncertainty

Verification evidence objects use these fields:

- `evidence_source`: repo-local path, command output, semantic-guard audit, or
  human decision record.
- `acquired_at`: ISO 8601 timestamp with timezone offset.
- `acquisition_method`: one of `file_read`, `tool_call`, `command`,
  `human_review`, or `manual_record`.
- `evidence_kind`: one of `file`, `test`, `plugin_validator`, `codex_cli`,
  `semantic_guard_audit`, or `human_decision`.
- `summary`: short evidence summary.
- `inference_status`: one of `confirmed`, `inferred`,
  `pending_human_decision`, or `stale`.
- `pending_decision`: boolean.

Keep command evidence, inference, and human acceptance separate. Passing tests
prove observed behavior at a time; they do not prove human acceptance or future
runtime state.

## Command Output Boundary

For command evidence:

- stdout: command result, JSON output when `--json` is used, or human-readable
  CLI result otherwise.
- stderr: process diagnostics, usage errors, dependency failures, or runtime
  failure details.
- exit code `0`: command succeeded.
- non-zero exit code: usage failure, dependency failure, validation failure,
  runtime failure, unavailable plugin, unavailable MCP server, or failed audit.

Record exact command, stdout summary, stderr summary, exit code, and timestamp
when converting observed verification into a durable acceptance record.

## Shallow Recovery Surface

- `context`: Continuity Concentrator is a continuity layer for long-running
  coding-agent work. It concentrates specifications, decisions, evidence,
  unresolved questions, and progress state into recoverable surfaces.
- `current_state`: repo-local prototype exists with schemas, examples,
  non-writing `continuity_bundle` selection by default, explicit provisional
  generation, additive read-only `resolve_references`, project-local skill source,
  repo-local plugin package draft, deployment docs, coherence policy,
  read-elision policy, lifecycle policy, bounded permitted-source mtime
  freshness checks, task-local escalation, and activation decision surface.
- `action`: refresh the remaining acceptance evidence before selecting an
  activation path; do not activate silently.
- `detail_refs`: `docs/prototype-brief-2026-06-25.md`,
  `docs/fragment-model.md`, `docs/example-artifacts.md`,
  `docs/mcp-continuity-bundle-contract.md`, `docs/mcp-deployment.md`,
  `docs/reference-resolution.md`, `docs/repo-local-usage.md`, `docs/coherence-policy.md`,
  `docs/read-elision.md`, `docs/plugin-package.md`, `docs/activation-decision.md`,
  `examples/acceptance/prototype.acceptance-review-bundle.json`,
  `examples/decisions/activation-path.pending.record.yaml`, and
  `examples/debts/add-continuity-bundle-tool.debt.yaml`.

## Acceptance Criteria

The prototype can be treated as review-ready when these criteria are met:

1. The conceptual purpose, boundary, model direction, and non-goals are recorded
   outside the chat transcript.
2. The artifact model has concrete examples and schema validation.
3. Parent-child recovery and relation-edge coherence are represented in example
   artifacts.
4. A future agent can obtain a task-scoped refs-only recovery surface through
   `continuity_bundle`.
5. Unknowns, inferred claims, stale candidates, and continuity debt remain
   explicit.
6. The recovery surface states when detail refs can stay unread, when deeper
   reads are mandatory, and which selected refs actively triggered escalation.
7. Generated bundle and manifest files are confined to `var/generated/continuity/`
   and are not durable truth until reviewed.
8. The MCP server can run project-locally without global registration.
9. The repo-local plugin package can be validated without installing it.
10. Runtime activation remains a recorded human decision, not an implicit side
   effect of creating files.
11. Completion evidence and residual risk are visible before a human acceptance
    decision.
12. UUID/entity references can be resolved through an additive read-only batch
    surface whose default projection omits full identity and whose ambiguity,
    stale-handle, and projection bounds are explicit.

## Evidence Map

| Criterion | Evidence |
| --- | --- |
| 1 | `README.md`, `docs/boundary.md`, `docs/prototype-brief-2026-06-25.md` |
| 2 | `docs/schemas/`, `examples/`, `tests/test_example_artifacts.py` |
| 3 | `examples/nodes/`, `examples/relations/`, `examples/views/schema-plus-inspection.yaml` |
| 4 | `docs/mcp-continuity-bundle-contract.md`, `src/continuity_concentrator/bundle.py`, `tests/test_continuity_bundle_tool.py` |
| 5 | `examples/bundles/add-continuity-bundle-tool.bundle.yaml`, `examples/manifests/add-continuity-bundle-tool.manifest.yaml`, `examples/debts/add-continuity-bundle-tool.debt.yaml` |
| 6 | `docs/coherence-policy.md`, `docs/read-elision.md`, `docs/schemas/continuity-bundle-response-v0.schema.json`, `examples/mcp/continuity_bundle.response.yaml`, `tests/test_continuity_bundle_tool.py` |
| 7 | `docs/generated-artifact-lifecycle.md`, generated artifact tests in `tests/test_continuity_bundle_tool.py` |
| 8 | `docs/mcp-deployment.md`, `docs/repo-local-usage.md`, MCP stdio smoke tests in `tests/test_continuity_bundle_tool.py` and `tests/test_reference_resolver.py` |
| 9 | `plugins/continuity-concentrator/`, `docs/plugin-package.md`, `tests/test_plugin_package.py` |
| 10 | `docs/activation-decision.md`, `examples/fragments/decision.activation-path-pending-v0.yaml`, `examples/decisions/activation-path.pending.record.yaml`, `tests/test_activation_decision.py` |
| 11 | this document, `examples/acceptance/prototype.acceptance-review-bundle.json`, and semantic-guard finish-check evidence |
| 12 | `docs/reference-resolution.md`, the two reference-resolution schemas and fixtures, `src/continuity_concentrator/reference_resolver.py`, and `tests/test_reference_resolver.py` |

## Latest Observed Verification

Refresh these entries before any runtime activation or publication claim.

| Check | Latest observed result |
| --- | --- |
| `uv run --locked --offline --python 3.13 --extra test python -m unittest discover -s tests -q` | Observed 2026-09-01 from this source checkout after the bounded freshness/escalation additions: `Ran 114 tests ... OK`. |
| `uv run --locked --offline --python 3.11 --extra test python -m unittest discover -s tests -q` | Observed 2026-08-25T16:09:24+09:00 on CPython 3.11.15 from this source checkout: `Ran 106 tests ... OK`. |
| `uv run --python 3.13 --with pyyaml python ${CODEX_HOME:-$HOME/.codex}/skills/.system/plugin-creator/scripts/validate_plugin.py plugins/continuity-concentrator` | Latest observed: plugin validation passed. |
| `semantic-guard audit-conventions --kind document --file docs/read-elision.md` | Latest observed: `status=pass`, `score=1.0`. |
| `semantic-guard audit-conventions --kind document --file docs/prototype-acceptance.md` | Latest observed: `status=pass`, `score=1.0`. |
| `semantic-guard validate-acceptance-bundle --file examples/acceptance/prototype.acceptance-review-bundle.json` | Latest observed: `valid=true`, `errors=[]`. |
| `codex mcp list --json` | Latest observed: no `continuity-concentrator` entry. It should remain absent unless global registration is deliberately selected. |
| `codex plugin list` | Latest observed: no `continuity-concentrator` entry. It should remain absent unless plugin installation is deliberately selected. |

## Unresolved Decisions

- `decision.activation-path-pending-v0`: the user has not selected whether to
  keep repo-local only, install the plugin, register global MCP only, or defer.
- final human acceptance: this document provides evidence, but acceptance,
  revision request, defer, or rejection remains a human decision. The current
  acceptance review bundle keeps `final_human_decision.status` as `pending`.

## Residual Risk

- Command evidence can go stale when dependencies, Codex CLI behavior, or plugin
  command behavior changes.
- Automatic freshness is bounded to permitted canonical `docs/` and `examples/`
  mtimes. It does not cover `src/`, content hashes, clock skew, or arbitrary
  project revisions.
- Generated output refuses overwrite and rolls back an incomplete pair commit,
  but slug normalization remains many-to-one and can safely block a second task.
- `continuity-manifest/v0` has no `task.id`; v0 pairing uses exact bundle id plus
  summary and exact manifest summary until a versioned schema migration.
- Task-local activation and generation relevance uses fixed exact refs and task
  terms. The closure checks known omissions and unrelated insertions, but the
  heuristic is not a general semantic relevance solver.
- The repository path is embedded in the repo-local plugin MCP config; moving the
  checkout requires updating `plugins/continuity-concentrator/.mcp.json`.
- The prototype is intentionally repo-local; its default selection mode is
  non-writing while explicit generation is write-capable. It does not yet solve
  broad source discovery, sibling consistency at scale, or automatic promotion.
- The source-checkout resolver paths are covered, but the wheel does not package
  repository schemas and examples and is not an accepted runtime artifact.
- The workspace is not currently a Git repository, so git diff evidence is not
  available from this checkout.

## Stop Conditions

Stop before claiming acceptance when:

- unit tests fail.
- plugin validation fails.
- semantic-guard convention audit fails for this document.
- `codex plugin list` already shows `continuity-concentrator` but no decision
  record explains installation.
- `codex mcp list --json` already shows `continuity-concentrator` but no
  decision record explains global registration.
- activation path is not selected and the next step would alter Codex runtime
  state.

## Next Action

Refresh the remaining plugin, runtime-list, acceptance-bundle, and target
environment evidence. Select an activation path only after the bounded
freshness and task-local escalation limits are deliberately accepted or
deferred.
