# Read Elision

Status: draft; applies to the v0 repo-local prototype.

Read elision is the stronger requirement behind shallow recovery. A continuity
surface should not merely preserve enough information for later recovery. It
should also make many routine development steps possible without opening the
underlying detail files.

This does not mean details are obsolete. It means `detail_refs` are escalation
paths by default, not a mandatory reading list.

## Document Profile

- `profile_schema_version`: `read-elision-policy/v0`.
- `repository_id`: `continuity-concentrator`.
- `public_surfaces`: `continuity-bundle-response/v0` and
  `continuity-bundle/v0`.
- `commands`: unittest discovery and semantic-guard convention audit.
- `output_shapes`: JSON/YAML objects containing `read_elision`.
- `exceptions`: this policy does not accept work, activate runtime state,
  install plugins, register MCP servers, or promote generated artifacts.
- `non_goals`: global source discovery, automatic evidence approval, and any
  claim that source or evidence reads are never needed.

Repository-profile internal domain: this policy applies only to the
`continuity-concentrator` repo-local prototype.

Exception boundaries:

- `read_elision` is a field inside existing versioned artifacts, not an
  independent artifact with its own top-level `schema_version`.
- failed MCP responses use the existing `continuity-bundle-response/v0` error
  envelope and do not carry `data.read_elision`.
- this policy is not a global Codex instruction and does not alter behavior
  outside this repository.

## Required Surface

The machine-readable field is `read_elision`.

```yaml
read_elision:
  status: partial
  summary: Use this continuity surface first; detail_refs are escalation refs, not a default reading list.
  safe_without_detail_read:
    - Orient to the selected task, graph refs, known pending decisions, and next action.
  must_read_detail_when:
    - The action edits source, schemas, deployment, activation, plugin packaging, or files named in detail_refs.
  active_escalation_refs:
    - ref: rel.example-stale-propagates
      reason: Selected relation has type stale_propagates_to.
  basis_refs:
    - docs/coherence-policy.md
    - docs/read-elision.md
```

Required keys:

- `status`: `supported`, `partial`, or `not_supported`.
- `summary`: one sentence describing how much can be trusted without deeper
  reads.
- `safe_without_detail_read`: actions that may proceed from the continuity
  surface alone.
- `must_read_detail_when`: escalation triggers that require opening deeper
  material before acting.
- `active_escalation_refs`: refs selected in this response that make deeper
  reads mandatory for work depending on them.
- `basis_refs`: the policy or contract refs that justify the field.

## Versioned Shape Contract

`read_elision` is versioned through its enclosing artifact.

- response schema: `docs/schemas/continuity-bundle-response-v0.schema.json`.
- bundle schema: `docs/schemas/continuity-bundle-v0.schema.json`.
- response `schema_version`: `continuity-bundle-response/v0`.
- bundle `schema_version`: `continuity-bundle/v0`.

Field contract:

| Field | Type | Required | Values |
| --- | --- | --- | --- |
| `status` | string enum | yes | `supported`, `partial`, `not_supported` |
| `summary` | string | yes | non-empty |
| `safe_without_detail_read` | array of strings | yes | one or more non-empty strings |
| `must_read_detail_when` | array of strings | yes | one or more non-empty strings |
| `active_escalation_refs` | array of `{ref, reason}` objects | yes | zero or more selected refs |
| `basis_refs` | array of strings | yes | one or more non-empty path refs |

Outcome envelope:

- success payload: `data.read_elision` in `continuity-bundle-response/v0`, or
  top-level `read_elision` in `continuity-bundle/v0`.
- failure payload: the existing MCP response `error` object; `read_elision`
  is not required on failed responses.
- metadata: existing `meta.source_scope.mode` and `meta.generated` on MCP
  responses.

Failure shape:

- `ok`: false.
- `error.code`: stable string.
- `error.message`: human-readable message.
- `error.detail`: structured object.
- `error.hint`: next-action hint string.

Verification:

- fixture: `examples/mcp/continuity_bundle.response.yaml`.
- generated artifact test: `tests/test_continuity_bundle_tool.py`.
- schema/reference test: `tests/test_example_artifacts.py`.
- coherence policy: `docs/coherence-policy.md`.
- representative command:
  `uv run --python 3.13 --extra test python -m unittest discover -s tests -v`.
- expected representative result: unit tests pass and both the fixture response
  and generated bundle validate against their schemas.

CLI stream boundary for representative verification:

- stdout/stderr: inherited from Python unittest and dependency tools; the
  `read_elision` policy does not define a new CLI stream contract.
- exit code `0`: representative verification succeeded.
- non-zero exit code: tests, usage, dependency resolution, schema validation,
  or runtime startup failed; read the command diagnostics before relying on the
  result.

Evidence and uncertainty:

- this field does not create new evidence claims.
- uncertainty remains in `missing`, `inferred`, `stale_candidates`, `debt`, and
  pending decision records.
- timestamps remain on enclosing bundle or manifest records, using ISO 8601
  strings with timezone offsets when present.

## Operating Rule

Use the continuity surface first.

If the intended action fits `safe_without_detail_read` and no escalation trigger
matches, continue without reading the underlying detail files. If any trigger in
`must_read_detail_when` matches, open the required refs before editing,
deciding, promoting, or registering anything.

If `active_escalation_refs` is non-empty, treat those refs as response-local
reasons to open deeper material before acting on the flagged area. The response
may still be used for orientation, status reporting, and planning.

`active_escalation_refs` is rule-derived. The tool must not add entries because
an agent personally observed a risk; it may add entries only when the fixed
rules in `docs/coherence-policy.md` match selected refs.

The rules are task-local. Activation escalation requires activation terms or an
exact selected activation/deployment/debt ref. Generation escalation requires
`output.artifact_mode=generate_missing`, generation terms, or an exact selected
lifecycle ref. Selected `stale_propagates_to`, `conflicts_with`, and
`overlaps_with` relations and selected open debt remain direct escalation
witnesses. A pending activation record merely present in the broad detail-ref
pool is not enough to activate it for an unrelated task.

Before returning success, the implementation independently checks this closure.
It rejects missing relation, debt, activation, or generation witnesses, and it
rejects activation or generation witnesses injected into an unrelated task.
This check uses the existing `artifact_constraints_unsatisfied` failure envelope;
it does not add a new response field or schema version.

## Safe Without Detail Read

The v0 surface may support these actions without opening deeper refs:

- orienting to task scope, selected graph refs, pending decisions, and next
  action.
- reporting current continuity state and task-relevant unresolved boundaries.
- choosing a next inspection step.
- doing low-risk documentation or planning that does not modify public behavior,
  schema, runtime activation, plugin packaging, generated artifact promotion, or
  ownership boundaries.

## Mandatory Detail Read

Read the relevant detail refs before acting when:

- editing source, schemas, deployment documents, activation records, plugin
  packaging, or any file named in `detail_refs`.
- changing MCP request or response shapes, public I/O, global configuration, or
  runtime registration.
- promoting generated artifacts into durable examples.
- the planned action depends on missing, inferred, stale, debt, or pending
  decision material.
- changing ownership, responsibility boundaries, parent-child hierarchy, or
  relation semantics.
- evidence freshness is unknown and the action would rely on the stale-prone
  claim.

## v0 Placement

`read_elision` appears in:

- `continuity-bundle-response/v0` as `data.read_elision`, so an MCP caller can
  decide whether deeper reads are needed before opening the bundle or manifest.
- `continuity-bundle/v0` as `read_elision`, so a task bundle remains usable
  outside MCP transport.
- `docs/coherence-policy.md` as the rule source for relation-driven
  `active_escalation_refs`.

The manifest continues to expose `context.current_state`, `context.action`, and
`context.detail_refs`. It is a handoff surface, not the only read-elision
authority in v0.

## Non-goals

- no claim that source code, specs, or evidence can always be skipped.
- no automatic approval, acceptance, runtime activation, or priority decision.
- no replacement for `semantic-guard` audit or `resource-control-plane`
  management.
- no external source adapter or global memory ingestion in v0.
