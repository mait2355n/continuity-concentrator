# Fragment Model

This is a draft model for the first implementation pass.

## Continuity Node

Node records provide the recovery hierarchy. They are optimized for shallow
resumption, not for storing all details inline.

```yaml
schema_version: continuity-node/v0
id: area.example
kind: area
status: active
scope: example-workspace/model
summary: One-line statement of the recovery area.
context: What this area is for.
current_state: What is true now.
action: What should happen next.
parent: project.example
children:
  - unit.example
relation_refs:
  - rel.example-contains-unit
detail_refs:
  - docs/example.md
evidence_refs:
  - docs/prototype-brief.md
debt_refs:
  - debt.example
freshness:
  last_checked: null
  stale_when:
    - The model documentation changes.
```

## Continuity Relation

Relation records are information-bearing edges. Use them when the relationship
itself has reason, evidence, status, effect, or stale propagation.

```yaml
schema_version: continuity-relation/v0
id: rel.unit.depends-on-schema
kind: relation
type: depends_on
status: confirmed
source: unit.example
target: schema.example
reason: The unit serializes this schema.
effect: Schema changes may require unit updates.
evidence_refs:
  - docs/schemas/example.schema.json
freshness:
  last_checked: null
  stale_when:
    - The schema changes.
```

## Continuity View

Views are purpose-specific reading surfaces assembled from nodes and relations.
They are strand-like, but this project does not claim Releasable Strand
conformance in v0.

```yaml
schema_version: continuity-view/v0
id: view.example
kind: view
status: active
purpose: Show the current prototype slice.
scope: example-workspace/prototype
entry_node: project.example
node_refs:
  - project.example
  - area.example
relation_refs:
  - rel.example-contains-area
context: Why this view exists.
current_state: What can be resumed from it.
action: What should happen next.
detail_refs:
  - docs/example.md
debt_refs:
  - debt.example
```

## Read Elision Surface

Read elision is the condition under which an agent may continue from the
continuity surface without opening the underlying detail files.

`detail_refs` are escalation refs, not a default reading list. The surface must
say both what is safe without deeper reads and what forces deeper reads.

```yaml
read_elision:
  status: partial
  summary: Use this continuity surface first; detail_refs are escalation refs, not a default reading list.
  safe_without_detail_read:
    - Orient to scope, current state, pending decisions, and next action.
  must_read_detail_when:
    - The action edits source, schemas, runtime activation, plugin packaging, or files named in detail_refs.
  basis_refs:
    - docs/read-elision.md
```

Use `read_elision` on task-time bundle and MCP response surfaces in v0. Do not
use it to claim that evidence, source code, or human decisions can always be
skipped.

## Continuity Fragment

```yaml
schema_version: continuity-fragment/v0
id: design.example-boundary
kind: design
status: draft
subject:
  name: Example boundary
  scope: example-workspace
summary: Short statement of what must be carried forward.
contracts:
  - Stable responsibility or invariant.
non_goals:
  - What this fragment must not imply.
evidence:
  - type: file
    ref: docs/example.md
uncertainty:
  - status: inferred
    claim: Something useful but not yet confirmed.
freshness:
  last_checked: null
  stale_when:
    - The referenced file changes.
related:
  - decision.example
```

## Continuity Manifest

```yaml
schema_version: continuity-manifest/v0
task: Short task description.
consulted:
  - design.example-boundary
missing:
  - id: spec.missing-component
    reason: Needed for responsibility boundary, but no fragment exists.
    impact: Refactor may move behavior into the wrong owner.
inferred:
  - claim: Current behavior appears read-only.
    basis: Current code scan.
    status: inferred
stale_candidates:
  - design.old-boundary
debt:
  - Missing confirmed ownership fragment for the target component.
```

## State Values

- `draft`: written but not yet checked against enough evidence.
- `inferred`: reconstructed from current evidence; not confirmed.
- `confirmed`: checked against explicit evidence or human decision.
- `stale`: evidence may no longer match the current project state.
- `superseded`: replaced by another fragment.

The first implementation should treat unknowns as first-class output, not as failure noise.

## Recovery Tree and Coherence Edges

Use the tree for reading order and shallow recovery:

```text
Project -> Area -> Unit -> Fragment
```

Use relations for coherence:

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

Parent-child fields may remain on nodes in v0 for quick recovery, but `contains`
relations should also exist where graph coherence matters.
