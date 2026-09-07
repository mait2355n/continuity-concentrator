# Coherence Policy

Status: draft; applies to the v0 repo-local prototype.

This document defines the next precision layer for Continuity Concentrator:
sibling coherence, stale propagation, and response-local read-elision
escalation.

## Document Profile

- `profile_schema_version`: `continuity-coherence-policy/v0`.
- `repository_id`: `continuity-concentrator`.
- `public_surfaces`: relation examples, `continuity-bundle-response/v0`, and
  `continuity-bundle/v0`.
- `commands`: unittest discovery and semantic-guard convention audit.
- `output_shapes`: YAML/JSON objects containing relation refs and
  `read_elision.active_escalation_refs`.
- `exceptions`: this policy does not solve full graph consistency, install
  plugins, register MCP servers, accept the prototype, or promote generated
  artifacts.
- `non_goals`: automatic conflict resolution, broad source discovery, global
  memory ingestion, and replacing audit or management systems.

Repository-profile internal domain: this policy applies only to the repo-local
Continuity Concentrator prototype.

Exception boundaries:

- this document is a policy source, not a standalone artifact schema.
- it does not create a new CLI or MCP tool.
- it does not decide whether a flagged relation is correct.
- it does not make activation, acceptance, registration, or promotion decisions.

## Record Surface

- `context`: option 3 refines sibling coherence, stale propagation, and
  read-elision precision before runtime activation.
- `current_state`: the selected task bundle and manifest pair is the shallow
  current authority. Permitted repo-local dependencies are checked by mtime,
  and response/bundle surfaces expose task-local escalation refs.
- `action`: use selected `active_escalation_refs` to decide which refs must be
  opened before acting on flagged material.
- `detail_refs`: `docs/read-elision.md`,
  `docs/mcp-continuity-bundle-contract.md`,
  `docs/schemas/continuity-bundle-response-v0.schema.json`,
  `docs/schemas/continuity-bundle-v0.schema.json`, and
  `tests/test_continuity_bundle_tool.py`.

## Contract Boundary

This policy is not a separate record schema. It constrains existing versioned
artifacts:

- `continuity-relation/v0`: relation records carry coherence meaning.
- `continuity-bundle-response/v0`: `data.read_elision.active_escalation_refs`
  lists selected refs that force deeper reads for this response.
- `continuity-bundle/v0`: `read_elision.active_escalation_refs` preserves the
  same precision outside MCP transport.

Outcome envelope:

- success payload: `data.read_elision.active_escalation_refs` in
  `continuity-bundle-response/v0`, or top-level
  `read_elision.active_escalation_refs` in `continuity-bundle/v0`.
- metadata: existing `meta.source_scope.mode` and `meta.generated` on MCP
  responses.
- detail field: each active escalation item has `ref` and `reason`.
- empty result: an empty `active_escalation_refs` array means no response-local
  escalation ref was selected by the v0 heuristic.

Failure shape remains the MCP response `error` object:

- `ok`: false.
- `error.code`: stable string.
- `error.message`: human-readable message.
- `error.detail`: structured object.
- `error.hint`: next-action hint.

The policy itself has no stdout, stderr, or exit-code contract. Representative
verification uses Python unittest; exit code `0` means the checked contracts
passed, and non-zero means tests, schemas, dependency resolution, or runtime
startup failed.

Evidence and uncertainty:

- timestamps remain on enclosing relation, bundle, manifest, or decision
  records as ISO 8601 strings with timezone offsets when present.
- selected relation refs are evidence pointers, not proof that the target is
  currently stale or wrong.
- inferred, stale, missing, debt, and pending-decision state remains in the
  existing artifact fields and is not collapsed into `active_escalation_refs`.

## Current Authority And Automatic Freshness

For the implemented v0 slice, the exact task-matched bundle and manifest pair
is the current shallow recovery authority. The selected bundle's timezone-aware
`generated_at` is also the checked-at marker for that pair. This reuses the
existing v0 contract; it does not add a revision or hash field.

The evaluator collects dependency paths from the bundle's consulted sources,
bundle/manifest entity refs, and their handoff/context detail refs. It then
checks only canonical `docs/` and `examples/` paths whose source families the
request permits. If one of those paths has an mtime after `generated_at`, or the
marker is missing, invalid, or timezone-naive, `continuity_bundle` returns
`artifact_constraints_unsatisfied` instead of a normal current-state success.

`docs/prototype-brief-2026-06-25.md` is classified as a historical origin
snapshot, not the current-state authority, and is excluded from this freshness
comparison. Source code under `src/` is not a declared v0 source family, so this
bounded evaluator does not claim source-code freshness. Content hashes, clock
skew handling, arbitrary project roots, and automatic artifact refresh remain
outside this slice.

## Sibling Coherence

Parent-child hierarchy controls recovery order. It does not prove that sibling
units agree.

Sibling or cross-unit coherence belongs in relation records:

- `overlaps_with`: two units cover nearby responsibility and may duplicate
  scope.
- `conflicts_with`: two units assert incompatible contracts or actions.
- `depends_on`: one unit needs another artifact or unit to remain valid.
- `supersedes`: one unit replaces another.
- `stale_propagates_to`: a change in one unit should make another unit or
  artifact a review candidate.

Do not encode sibling coherence by copying large summaries into both nodes. Use
the relation edge as the place where reason, effect, evidence, and freshness
live.

## Stale Propagation

`stale_propagates_to` is not proof that the target is stale now. It is a rule
that says a source change should force target review.

For v0, stale propagation is response-local:

- if a selected relation has type `stale_propagates_to`, the relation ref should
  appear in `active_escalation_refs`.
- if a selected relation has type `conflicts_with` or `overlaps_with`, the
  relation ref should also appear in `active_escalation_refs`.
- if a selected debt ref is present, that debt ref should appear in
  `active_escalation_refs`.
- if the task or selected refs are activation-relevant, the pending activation
  decision record should appear in `active_escalation_refs`.
- if the request writes through `generate_missing` or selects generated-artifact
  lifecycle material, the lifecycle document should appear in
  `active_escalation_refs`.

This is deliberately weaker than a full graph solver. The response reports why
deeper reads may be required; it does not decide correctness or priority.

## Deterministic Escalation Rules

`active_escalation_refs` must be derived by fixed rules over already-selected
refs. It must not be filled by an agent's ad hoc observation, judgement, or
summary of nearby prose.

Rule table:

| Selected material | Rule result |
| --- | --- |
| relation type `stale_propagates_to` | add the relation ref |
| relation type `conflicts_with` | add the relation ref |
| relation type `overlaps_with` | add the relation ref |
| selected debt ref | add the debt ref |
| activation-relevant task or selected ref | add the pending activation decision record ref |
| `artifact_mode=generate_missing` or selected generated-artifact lifecycle ref | add `docs/generated-artifact-lifecycle.md` |
| other relation types such as `contains`, `depends_on`, `produces`, `consumes`, `derived_from`, `evidence_for`, or `supersedes` | do not add the relation ref by this rule alone |

Activation relevance comes from fixed task terms and exact activation refs;
generation relevance comes from the explicit artifact mode, fixed task terms,
and exact lifecycle refs. An independent closure check rejects a response when
a required escalation is absent or when activation/generation escalation is
injected into an unrelated task. The output is therefore a rule-derived closure
over the selected response surface, not an observation made by the current
coding agent.

## Read-Elision Precision

Static `must_read_detail_when` rules are not enough. A caller also needs to know
which selected refs made this response partial.

`active_escalation_refs` gives that response-local answer:

```yaml
read_elision:
  status: partial
  active_escalation_refs:
    - ref: rel.example-stale-propagates
      reason: Selected relation has type stale_propagates_to.
```

When `active_escalation_refs` is non-empty, the caller may still use the response
for orientation, reporting, and planning. The caller must open the relevant refs
before editing, registering, promoting, or relying on the flagged material.

## Verification

Representative checks:

- `tests/test_continuity_bundle_tool.py` verifies a current control, a
  source-mtime stale fault through MCP stdio, unrelated activation rejection,
  and required-ref omission mutations.
- `tests/test_example_artifacts.py` verifies schema and reference integrity.
- `docs/read-elision.md` defines the field-level read-elision contract.

Run:

```sh
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
```
