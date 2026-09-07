# MCP Deployment

Status: project-local deployment contract for the prototype.

This document is for a Codex session or maintainer that needs to run the
`continuity_bundle` and `resolve_references` MCP surfaces without relying on
conversation context.

## Purpose

The deployment surface must prove three things:

- the repo-local MCP server can start over stdio.
- the server exposes `continuity_bundle` and `resolve_references`.
- global Codex registration remains a deliberate manual action.

This document does not install anything globally.

## Repository Profile

Repository-profile shape: profile schema_version, repository id, public
surfaces, commands, output shapes, exceptions, and non-goals.

Repository profile fields:

- `profile_schema_version`: `continuity-mcp-deployment/v0`.
- `repository_id`: `continuity-concentrator`.
- `public_surfaces`: MCP stdio server, `continuity_bundle` and
  `resolve_references` tools, optional Codex MCP registration command, and
  project-local skill source.
- `commands`: `uv run --python 3.13 continuity-concentrator-mcp`, `uv run --python 3.13 --project "$REPO" continuity-concentrator-mcp`, and optional `codex mcp add continuity-concentrator -- ...`.
- `output_shapes`: `continuity-bundle-response/v0` and
  `continuity-reference-resolution-response/v0`.
- `schema_sources`: the bundle request/response schemas and the reference
  resolution request/response schemas under `docs/schemas/`.
- `exceptions`: global registration and global skill installation are not performed by this document.
- `non_goals`: external adapters, unreviewed additional MCP tools, generated
  artifact promotion, and hidden user configuration writes.

Exception boundaries: this document may describe global registration commands,
but it does not execute them, mark them accepted, or make global availability a
prototype invariant.

## Executable Source

The executable contract is the `pyproject.toml` script:

```toml
[project.scripts]
continuity-concentrator-mcp = "continuity_concentrator.mcp_server:main"
```

The source tree is the durable project-local surface:

```text
/absolute/path/to/continuity-concentrator
```

The MCP server resolves continuity examples, schemas, docs, and generated
working output relative to that source tree.

## Project-Local Run

From the repository root:

```sh
uv run --python 3.13 continuity-concentrator-mcp
```

This starts an MCP stdio server. It is not a human-facing CLI; stdout is
reserved for MCP protocol messages. stderr is reserved for process diagnostics.
Exit-code behavior is inherited from the MCP server process:

- `0`: process ended normally.
- non-zero: startup, dependency, usage, or internal process failure.

There is no stable human-readable stdout output contract for this command.

For a command that works outside the repository root, use `--project`:

```sh
REPO=/absolute/path/to/continuity-concentrator
uv run --python 3.13 --project "$REPO" continuity-concentrator-mcp
```

## Smoke Verification

Run the behavior and stdio smoke tests with:

```sh
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
```

The smoke coverage must prove that:

- the server starts over stdio.
- `list_tools` includes `continuity_bundle`.
- `list_tools` includes `resolve_references`.
- `call_tool("continuity_bundle", ...)` returns the same structured response as
  the direct Python implementation.
- `call_tool("resolve_references", ...)` matches the literal versioned fixture.
- the `--project` invocation works when the current working directory is not the
  repository root.

Representative tests:

- `ContinuityBundleMcpSmokeTests.test_stdio_server_lists_and_calls_continuity_bundle`
- `ContinuityBundleMcpSmokeTests.test_stdio_server_runs_from_project_path_without_repo_cwd`
- `ReferenceResolverMcpSmokeTests.test_stdio_server_lists_and_calls_resolve_references`
- `DeploymentDocsTests.test_deployment_doc_matches_pyproject_entrypoint`

## Optional Global Codex Registration

Global registration is optional and writes durable user configuration. Do not
run this as an implicit prototype step.

When the user deliberately chooses global registration, the command shape is:

```sh
REPO=/absolute/path/to/continuity-concentrator
codex mcp add continuity-concentrator -- uv run --python 3.13 --project "$REPO" continuity-concentrator-mcp
codex mcp get continuity-concentrator --json
```

Expected registration shape:

- name: `continuity-concentrator`
- transport: stdio
- command: `uv`
- args: `run --python 3.13 --project /absolute/path/to/continuity-concentrator continuity-concentrator-mcp`
- auth: unsupported

Global removal, if needed, should be explicit:

```sh
codex mcp remove continuity-concentrator
```

## Skill Use

The project-local skill source is:

```text
skills/continuity-concentrator/SKILL.md
```

Until a global skill install or plugin install is deliberately performed,
another session should treat that file as the repository-local instruction
source. The skill should call the MCP tool when it is available and fall back to
reading repo-local docs and examples when it is not.

A repo-local plugin package draft also exists at:

```text
plugins/continuity-concentrator/
```

See `docs/plugin-package.md` before treating that draft as installed.

See `docs/activation-decision.md` before running plugin install or global MCP
registration commands.

## Output Contract

The deployed server exposes the same contract documented in
`docs/mcp-continuity-bundle-contract.md`.

The additive read-only resolver contract is documented separately in
`docs/reference-resolution.md`; its schema sources are
`continuity-reference-resolution-request-v0.schema.json` and
`continuity-reference-resolution-response-v0.schema.json`.

Request schema:

- `schema_version: continuity-bundle-request/v0`
- schema source: `docs/schemas/continuity-bundle-request-v0.schema.json`

Response schema:

- `schema_version: continuity-bundle-response/v0`
- schema source: `docs/schemas/continuity-bundle-response-v0.schema.json`

Successful calls return:

- `schema_version`: string, const `continuity-bundle-response/v0`.
- `tool`: string, const `continuity_bundle`.
- `ok`: boolean, value `true`.
- `data.bundle_ref`: string path or artifact ref.
- `data.manifest_ref`: string path or artifact ref.
- `data.node_refs`: array of strings.
- `data.relation_refs`: array of strings.
- `data.view_refs`: array of strings.
- `data.debt_refs`: array of strings.
- `data.detail_refs`: array of strings.
- `error`: null.
- `meta.source_scope.mode`: string, value `repo_local`.
- `meta.generated`: boolean.

Failed calls return:

- `schema_version`: string, const `continuity-bundle-response/v0`.
- `tool`: string, const `continuity_bundle`.
- `ok`: boolean, value `false`.
- `error.code`: string.
- `error.message`: string.
- `error.detail`: object.
- `error.hint`: string.
- `meta.source_scope.mode`: string, value `repo_local`.
- `meta.generated`: boolean.

Generated artifacts may be written only when the request explicitly sets
`output.artifact_mode: generate_missing`. Their lifecycle is governed by
`docs/generated-artifact-lifecycle.md`.

## Non-Goals

- no hidden global registration.
- no automatic skill installation.
- no external source adapters.
- no unreviewed MCP tools beyond `continuity_bundle` and `resolve_references`.
- no generated artifact promotion command.
