# Atlas And Folios

Status: v0 naming and record contract.

This document names the documentation artifacts produced by Continuity
Concentrator. The names are deliberately separate from audit records and
management records.

## Naming Contract

- `Continuity Atlas`: the whole generated documentation set for a project,
  system, repository, or bounded work area.
- `Continuity Folio`: one generated or attached document inside an atlas,
  focused on one target artifact, component, decision, subsystem, or work unit.
- `Folio Batch`: a batch input or output unit used to create many folios and
  one atlas manifest at once.

Japanese working names:

- Continuity Atlas: `継続図譜`.
- Continuity Folio: `継続箋`.
- Folio Batch: `継続束`.

`Atlas` is used because the collection is a navigable recovery map, not a
ledger, audit report, or final design document. `Folio` is used because each
record is a bounded sheet attached to a real target. `Batch` is used only for
bulk generation and should not become a durable conceptual unit.

Avoid `Codex` in these names. It conflicts with the runtime agent surface and
would make the generated documents sound like a separate authority.

## Responsibility Boundary

A Continuity Atlas stores recovery surfaces.

It may say:

- what target exists.
- what is currently known.
- what can be skipped during ordinary work.
- which deeper refs must be read before risky changes.
- which decisions, debts, stale refs, or missing sources remain.

It must not say:

- that implementation correctness is audited.
- that priority or resource allocation is decided.
- that a human has accepted the work.
- that runtime activation or publication has happened.

That boundary stays with:

- `semantic-guard` for audit.
- `resource-control-plane` for management.
- the user for acceptance.

## Versioned Records

The first record versions are:

- `continuity-atlas/v0`.
- `continuity-folio/v0`.
- `continuity-folio-batch/v0`.

Each atlas and folio has a shallow `record_surface`:

- `context`: what this record is about and why it exists.
- `current_state`: the current state, not the whole history.
- `action`: next action, stop condition, or explicit no-action state.
- `detail_refs`: deeper evidence or context refs.

This is the part an agent should read before opening implementation files. The
detail refs are escalation refs, not a default reading list.

## Recovery Rule

An agent may start from an atlas or folio when:

- the intended work is ordinary planning, status reporting, light
  documentation, or low-risk local implementation.
- the record surface is current enough for the requested action.
- no active escalation condition applies.

An agent must open deeper refs when:

- editing files named in `detail_refs`.
- changing public input/output, schema, deployment, activation, publication, or
  ownership boundaries.
- relying on inferred, stale, debt, missing, or pending-decision material.
- the target has no folio or the folio status is `stale` or `superseded`.

## Bulk Use

A Folio Batch lets an agent attach continuity documents to already-built work
without mutating those targets. The v0 generator writes into an explicit output
directory and creates:

- `atlas.yaml`.
- one `folios/*.folio.yaml` file per batch target.

Promotion into source examples or another durable location remains manual.
