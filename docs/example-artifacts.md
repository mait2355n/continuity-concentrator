# Example Artifacts

These examples show what Continuity Concentrator may create or return.

The examples use a self-hosted task:

> Add a first `continuity_bundle` MCP tool to Continuity Concentrator.

## Artifact Types

- `Continuity Fragment`: a reusable record that should survive beyond one task.
- `Continuity Node`: a hierarchical recovery unit for project, area, unit, or fragment scope.
- `Continuity Relation`: an information-bearing edge used for sibling coherence, dependency, conflict, evidence binding, and stale propagation.
- `Continuity View`: a purpose-specific reading surface assembled from nodes and relations.
- `Continuity Bundle`: the concentrated context selected for a specific task.
- `Continuity Manifest`: the shallow recovery surface for what was consulted, missing, inferred, stale, or carried forward.
- `Continuity Debt`: unresolved continuity work left after a task.
- `Continuity Atlas`: the whole generated documentation set for a bounded target.
- `Continuity Folio`: one generated or attached continuity document for a target.
- `Folio Batch`: an explicit bulk input for creating one atlas and many folios.
- `continuity_bundle` request/response: MCP-facing fixtures used by the first selector without embedding every detail; selection is non-writing by default and generation is explicit.
- `resolve_references` request/response: read-only batch identity fixtures whose
  default projection omits the full UUID and record body.
- coherence policy: sibling coherence, stale propagation, and response-local
  read-elision escalation rules.
- read-elision policy: machine-readable conditions for when detail refs can stay unread and when they must be opened.
- activation decision: pending choice for repo-local only, plugin install, global MCP only, or defer.
- prototype acceptance evidence: review surface that maps criteria to proof,
  residual risk, and unresolved human decisions without accepting the work.
- generated artifact lifecycle: policy for generated bundle and manifest files under `var/generated/continuity/`.
- MCP deployment: project-local run, smoke verification, optional global registration, and skill-use surface.
- repo-local usage: safe local inspection commands and expected response refs
  without runtime activation.
- daily development use: repo-local human-facing CLI for names and explicit
  atlas/folio generation.
- bulk documentation: non-mutating Folio Batch generation contract.
- plugin package draft: repo-local Codex plugin source that bundles the continuity skill and MCP config without installing globally.
- acceptance review bundle: semantic-guard-shaped human review material with
  final human decision left pending.

## Example Files

- `examples/fragments/design.boundary.yaml`
- `examples/fragments/decision.repo-local-v0.yaml`
- `examples/fragments/decision.generated-artifact-lifecycle-v0.yaml`
- `examples/fragments/decision.repo-local-plugin-package-v0.yaml`
- `examples/fragments/decision.activation-path-pending-v0.yaml`
- `examples/nodes/project.continuity-concentrator.yaml`
- `examples/nodes/area.model-foundation.yaml`
- `examples/nodes/unit.continuity-bundle-tool.yaml`
- `examples/relations/project-contains-area-model-foundation.yaml`
- `examples/relations/area-contains-unit-bundle-tool.yaml`
- `examples/relations/bundle-tool-produces-bundle.yaml`
- `examples/relations/bundle-tool-depends-on-bundle-schema.yaml`
- `examples/relations/bundle-tool-stale-propagates-to-manifest.yaml`
- `examples/views/schema-plus-inspection.yaml`
- `examples/bundles/add-continuity-bundle-tool.bundle.yaml`
- `examples/manifests/add-continuity-bundle-tool.manifest.yaml`
- `examples/debts/add-continuity-bundle-tool.debt.yaml`
- `examples/atlases/continuity-concentrator.atlas.yaml`
- `examples/folios/continuity-concentrator-prototype.folio.yaml`
- `examples/folio-batches/continuity-concentrator.batch.yaml`
- `examples/decisions/activation-path.pending.record.yaml`
- `examples/acceptance/prototype.acceptance-review-bundle.json`
- `examples/mcp/continuity_bundle.request.yaml`
- `examples/mcp/continuity_bundle.generate_missing.request.yaml`
- `examples/mcp/continuity_bundle.response.yaml`
- `examples/mcp/resolve_references.request.yaml`
- `examples/mcp/resolve_references.response.yaml`
- `docs/activation-decision.md`
- `docs/coherence-policy.md`
- `docs/read-elision.md`
- `docs/atlas-and-folios.md`
- `docs/daily-development-use.md`
- `docs/bulk-documentation.md`
- `docs/prototype-acceptance.md`
- `docs/repo-local-usage.md`
- `docs/mcp-deployment.md`
- `docs/plugin-package.md`

## Reading Order

This is a recovery order, not a mandatory reading list. Use `read_elision`
before opening deeper detail refs.

1. Read the project node.
2. Follow children into area and unit nodes.
3. Read relation examples to see sibling and dependency coherence.
4. Read the view as a purpose-specific surface.
5. Read the bundle as the task-time concentrated context.
6. Read the manifest as the handoff surface.
7. Read the debt file as the unresolved remainder.
8. Read the MCP request and response fixtures as the first tool surface.
9. Read the `generate_missing` request fixture to see explicit generated artifact mode.
10. Read `docs/generated-artifact-lifecycle.md` before treating generated artifacts as durable truth.
11. Read `docs/atlas-and-folios.md` before naming generated documentation sets.
12. Read `docs/daily-development-use.md` before using the human-facing CLI in ordinary development.
13. Read `docs/bulk-documentation.md` before generating folios for existing work.
14. Read the atlas, folio, and batch examples to see the first documentation attachment shape.
15. Read `docs/mcp-deployment.md` before trying to register or reuse the MCP server.
16. Read `docs/repo-local-usage.md` before inspecting the prototype without
    runtime activation.
17. Read `docs/plugin-package.md` before treating the repo-local plugin draft as installed.
18. Read `docs/activation-decision.md` before changing Codex runtime state.
19. Read `examples/decisions/activation-path.pending.record.yaml` before
    updating or executing activation decisions.
20. Read `docs/coherence-policy.md` before relying on relation-driven escalation.
21. Read `docs/read-elision.md` before deciding that detail refs can stay unread.
22. Read `docs/prototype-acceptance.md` before treating the prototype as accepted.
23. Read `examples/acceptance/prototype.acceptance-review-bundle.json` before
    making final human acceptance, revision, or defer decisions.

The examples intentionally include missing and inferred items. A polished but false complete bundle is worse than an incomplete bundle that exposes its gaps.

## Validation

The example artifacts are validated against JSON Schemas and reference-integrity checks:

```sh
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
```
