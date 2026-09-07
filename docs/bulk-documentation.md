# Bulk Documentation

Status: v0 Folio Batch contract.

Bulk documentation creates Continuity Folios for existing work from an explicit
batch input. This is the first step toward attaching continuity documents to
previously built systems without forcing an agent to reread every underlying
file.

## Purpose

The purpose is not to reconstruct truth automatically. The purpose is to create
bounded recovery surfaces that state:

- what target the folio is attached to.
- what is currently known.
- what action or stop condition applies.
- which detail refs exist when deeper reading is required.
- which attached refs are evidence, implementation, tests, commands, docs, or
  notes.

## Input

A Folio Batch uses `schema_version: continuity-folio-batch/v0`.

Required fields:

- `id`: stable batch id.
- `title`: human-readable batch title.
- `generated_at`: ISO 8601 generation timestamp or intended fixed timestamp.
- `atlas`: atlas id, title, purpose, and scope.
- `defaults`: default status and freshness rules.
- `targets`: one target per desired folio.

Each target supplies:

- `id`: folio id.
- `slug`: filename stem.
- `title`: folio title.
- `target`: target kind, ref, and display name.
- `record_surface`: shallow recovery surface.
- `attachments`: refs attached to the folio.

## Output

The v0 generator writes:

```text
<output-dir>/
  atlas.yaml
  folios/
    <slug>.folio.yaml
```

`atlas.yaml` uses `schema_version: continuity-atlas/v0`.

Each folio uses `schema_version: continuity-folio/v0`.

The generator also prints a JSON summary containing:

- `ok`.
- `atlas_ref`.
- `folio_refs`.
- `written`.
- `target_count`.

## Non-Mutation Rule

The generator writes only under the selected output directory.

It must not mutate:

- target source files.
- target repositories.
- `examples/` source fixtures.
- Codex runtime configuration.
- MCP or plugin registration state.

This keeps bulk documentation useful for historical work while avoiding silent
truth promotion.

## Review And Promotion

Generated folios are provisional.

Review before promotion:

1. Check that each `target.ref` points to the intended target.
2. Check that `record_surface.current_state` is accurate enough.
3. Move weak claims into missing, inferred, stale, or debt records when needed.
4. Confirm that `detail_refs` are sufficient for risky continuation.
5. Promote only after explicit review.

Promotion is outside the v0 CLI.
