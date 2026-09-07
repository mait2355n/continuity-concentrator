# Prototype Brief 2026-06-25

Status: historical snapshot of the 2026-06-25 prototype boundary. It records the state and decisions of that date; it is not current-state authority. Use `README.md`, `docs/mcp-continuity-bundle-contract.md`, current examples, and executable tests for present behavior.

This brief captures the decisions needed to move from concept discussion into the first prototype without relying on conversation context.

## Context

Continuity Concentrator was named and scoped as an independent continuity layer for long-running work.

The system exists because coding agents lose important context across long sessions, context-window limits, token budgets, elapsed time, and handoffs. The missing material is not only implementation detail. It includes specifications, decisions, project boundaries, unresolved questions, evidence, stale assumptions, and progress state.

The purpose is to let an agent recover the shape of a project quickly enough to
continue work without rereading everything, and in many routine cases without
opening the underlying detail files, while still exposing when deeper reads are
mandatory.

## Current State

- The workspace exists at `/absolute/path/to/continuity-concentrator`.
- `README.md` defines the system boundary and core terms.
- `docs/boundary.md` separates this system from audit and management layers.
- `docs/fragment-model.md` defines Node, Relation, View, Fragment, Bundle, Manifest, and Debt drafts.
- `docs/schemas/` defines JSON Schemas for the current example artifact set.
- `docs/example-artifacts.md` and `examples/` show generated artifact examples.
- `docs/activation-decision.md` defines the pending runtime activation options and stop conditions.
- `examples/decisions/activation-path.pending.record.yaml` records the current
  pending runtime activation decision without selecting or executing a path.
- `docs/prototype-acceptance.md` maps review-ready criteria to evidence,
  residual risk, and unresolved human decisions.
- `docs/read-elision.md` defines when detail refs are escalation refs rather
  than a default reading list.
- `docs/coherence-policy.md` defines sibling coherence, stale propagation, and
  active read-elision escalation refs.
- `examples/acceptance/prototype.acceptance-review-bundle.json` provides
  semantic-guard-shaped final human review material with the decision still
  pending.
- `docs/mcp-continuity-bundle-contract.md` defines the first MCP tool contract.
- `docs/repo-local-usage.md` defines safe repo-local inspection commands and
  expected response refs without runtime activation.
- `examples/mcp/` contains request and response fixtures for `continuity_bundle`.
- `src/continuity_concentrator/bundle.py` implements the repo-local refs-only response logic.
- `src/continuity_concentrator/mcp_server.py` exposes the first read-only MCP tool prototype.
- `docs/mcp-deployment.md` defines the project-local MCP deployment and smoke surface.
- `docs/plugin-package.md` defines the repo-local plugin package draft and install boundary.
- `plugins/continuity-concentrator/` contains a local plugin manifest, skill copy, and MCP config.
- `tests/test_example_artifacts.py` validates schema conformance and reference integrity.
- `tests/test_continuity_bundle_tool.py` validates deterministic selection, structured failure responses, the MCP wrapper, local stdio startup, and project-path stdio startup.
- No human-facing CLI commands, global MCP registration, external adapters, or global plugin or skill deployment exist yet.

## Contract Boundary

This brief is an orientation document, not the primary public I/O contract.

- `profile_schema_version`: `continuity-prototype-brief/v0`.
- `repository_id`: `continuity-concentrator`.
- versioned artifact schemas live under `docs/schemas/`.
- MCP request, success, failure, metadata, and error shapes are defined in
  `docs/mcp-continuity-bundle-contract.md`.
- repo-local command stream and exit-code boundaries are defined in
  `docs/repo-local-usage.md` and `docs/mcp-deployment.md`.
- acceptance record and command evidence boundaries are defined in
  `docs/prototype-acceptance.md`.
- read-elision shape and escalation rules are defined in `docs/read-elision.md`.
- coherence and stale-propagation escalation policy is defined in
  `docs/coherence-policy.md`.
- ISO 8601 timestamp, evidence, inferred, stale, missing, debt, and pending
  decision semantics are enforced by the artifact schemas and example tests.
- exceptions: this brief does not install plugins, register MCP servers,
  promote generated artifacts, accept the prototype, or supersede contract
  documents.

## Core Decision

Continuity Concentrator has completed the first **schema plus inspection** prototype slice, the first MCP contract fixture slice, and a read-only deterministic repo-local MCP prototype for `continuity_bundle`.

This slice makes the artifact model and first agent-facing read surface testable:

- hierarchy model: implemented as `Continuity Node`.
- information-bearing relations: implemented as `Continuity Relation`.
- task-time reading surface: implemented as `Continuity View`, `Continuity Bundle`, and `Continuity Manifest`.
- schema validation: implemented with JSON Schema and Python unittest.
- reference validation: implemented for node, relation, view, bundle, manifest, debt, and MCP fixture examples.
- tool validation: implemented for the repo-local `continuity_bundle` request, response, and structured errors.
- transport smoke validation: implemented for local MCP stdio startup, project-path startup, `list_tools`, and `call_tool`.
- read-elision validation: implemented as a machine-readable `read_elision`
  surface on the MCP response and task bundle.
- response-local escalation validation: implemented as
  `read_elision.active_escalation_refs`.

This keeps the first executable work focused on information integrity and a narrow read-only transport surface.

## System Boundary

Continuity Concentrator is not an audit system and not a management system.

- `semantic-guard` audits requirements, plans, diffs, finish state, and convention gaps.
- `resource-control-plane` or other management layers decide authority, priority, execution order, and ownership.
- Continuity Concentrator concentrates continuity material so either layer can use it honestly.

It must not:

- approve or reject work.
- decide project priority.
- replace human final judgment.
- store general chat history as source of truth.
- become a generic memory dump.

## Model Direction

The system should use a two-axis structure:

- **Tree for recovery**: parent-child hierarchy controls reading order and shallow recovery.
- **Edges for coherence**: information-bearing relations control sibling coherence, dependency, conflict, overlap, supersession, evidence binding, and stale propagation.

The planned layers are:

```text
Project
  Area
    Unit
      Fragment
        Evidence / Debt
```

Each layer must provide a shallow recovery surface:

```text
context
current_state
action
detail_refs
```

Long rationale, raw evidence, and detailed records should live behind references, not in the parent node.

Task-time surfaces should also expose `read_elision`, so agents know when
`detail_refs` can stay unread and when those refs must be opened before acting.

## Releasable Strand Adoption

Releasable Strand should be used as a conceptual testbed and design influence, not as a required file format in v0.

Adopt now:

- node-like records that hold information about themselves.
- relation edges that hold information about the relationship itself.
- view/strand-like groupings for a purpose-specific reading surface.
- unresolved, inferred, stale, and one-sided relations as first-class material.

Do not adopt yet:

- `.rsbd` or `.rsst` as storage format.
- RS notation.
- Releasable Strand conformance claims.
- visualizer requirements.
- full temporal semantics.

The v0 phrase is:

```text
RS-inspired continuity graph, not RS conformance.
```

## Artifact Types

The first prototype should make these artifacts concrete.

- `Continuity Node`: hierarchical recovery unit such as project, area, unit, or fragment.
- `Continuity Relation`: information-bearing edge between nodes or artifacts.
- `Continuity View`: purpose-specific reading surface assembled from nodes and relations.
- `Continuity Bundle`: task-scoped concentrated context returned for a work request.
- `Continuity Manifest`: shallow handoff surface for what was consulted, missing, inferred, stale, or carried forward.
- `Continuity Debt`: unresolved continuity work left after a task.
- `Read Elision`: explicit conditions for continuing from the continuity
  surface without opening deeper detail refs.

## Required Relation Types

Start with these relation types:

```text
contains
depends_on
overlaps_with
conflicts_with
supersedes
derived_from
evidence_for
stale_propagates_to
produces
consumes
```

Parent-child may remain as `parent` and `children` in v0 for easy recovery, but `contains` should exist as the graph-compatible relation type.

## Implemented Prototype Slice

Done:

- model documentation updated.
- JSON schemas added for current artifact types.
- node, relation, and view examples added.
- existing bundle, manifest, and debt examples updated to reference the graph model.
- MCP contract document added for `continuity_bundle`.
- request and response fixtures added for `continuity_bundle`.
- tests added for schema conformance and reference integrity.
- read-only MCP server prototype added for `continuity_bundle`.
- structured error responses added for invalid requests and unknown target refs.
- behavior tests added for the direct bundle function and MCP tool wrapper.
- deterministic repo-local selection added for target nodes, relations, views, debts, bundle refs, and manifest refs.
- local MCP stdio smoke test added without global registration.
- unknown task artifacts fail explicitly instead of reusing unrelated bundle or manifest refs.
- `output.artifact_mode=generate_missing` added for explicit generated bundle and manifest writes under `var/generated/continuity/`.
- tests added for generated artifact schema validity and non-mutation of `examples/`.
- generated artifact lifecycle policy added; v0 promotion is manual and automatic promotion is out of scope.
- project-local MCP deployment documented in `docs/mcp-deployment.md`.
- repo-local usage guide added in `docs/repo-local-usage.md`.
- project-path stdio smoke coverage added for running the MCP server outside the repository root.
- repo-local Codex plugin package draft added under `plugins/continuity-concentrator/`.
- read-elision policy added in `docs/read-elision.md`.
- coherence policy added in `docs/coherence-policy.md`.
- `continuity-bundle-response/v0` and `continuity-bundle/v0` expose
  `read_elision`.
- runtime activation decision document added in `docs/activation-decision.md`.
- machine-readable pending activation decision record added in
  `examples/decisions/activation-path.pending.record.yaml`.
- prototype acceptance evidence surface added in `docs/prototype-acceptance.md`.
- semantic-guard acceptance review bundle added in
  `examples/acceptance/prototype.acceptance-review-bundle.json`.

Verification command:

```sh
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
```

Latest observed result:

```text
Ran 39 tests ... OK
```

## Remaining Prototype Scope

Next do:

- select one runtime activation path from `docs/activation-decision.md`.
- review `docs/prototype-acceptance.md` before treating the prototype as
  accepted or ready for runtime activation.
- review `examples/acceptance/prototype.acceptance-review-bundle.json` before
  recording final human acceptance, revision, or defer.
- use `docs/repo-local-usage.md` for inspection before runtime activation.
- keep generation minimal; do not invent broad search or external adapters.

Do not:

- implement additional MCP tools beyond `continuity_bundle`.
- implement CLI commands beyond the MCP entrypoint script.
- silently install, register, or globally deploy the MCP server, plugin, or skill.
- add external adapters.
- search Chronicle, Gmail, browser history, Discord, or other repositories automatically.

## Initial Test Surface

The first executable check should verify:

- every example parses.
- every example matches its schema.
- every referenced `id` exists in examples or declared external refs.
- every relation has a valid `source`, `target`, `type`, `status`, and `evidence_refs` when required.
- every `parent` points to an existing node.
- every `children` item points to an existing node.
- every `stale_propagates_to` target exists.
- bundle and manifest examples do not consult missing artifacts as if confirmed.

## Next Action

Move from project-local prototype to operational use:

1. Select one runtime activation path from `docs/activation-decision.md`.
2. If activation is selected, run only the commands for that selected path.
3. Keep generated artifact promotion manual in v0.
4. Keep deployment docs and smoke checks synchronized with the selected registration path.
5. Do not add external adapters until repo-local deployment is proven.

Only after plugin installation or global registration is deliberately decided should broader source adapters be considered.
