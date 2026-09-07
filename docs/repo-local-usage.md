# Repo-Local Usage

Status: project-local usage guide.

This document is for running and inspecting the `continuity_bundle` and
`resolve_references` MCP surfaces without changing Codex runtime state.

It does not install a plugin.

It does not register global MCP.

## Document Profile

Repository-profile shape: profile schema_version, repository id, public
surfaces, commands, output shapes, exceptions, and non-goals.

- `profile_schema_version`: `continuity-repo-local-usage/v0`.
- `repository_id`: `continuity-concentrator`.
- `public_surfaces`: local test command, direct bundle and reference response
  checks, MCP stdio entrypoint, expected response refs, stop conditions, and
  next action.
- `commands`: unittest discovery, direct Python response check,
  `uv run --python 3.13 continuity-concentrator-mcp`, and
  `uv run --python 3.13 --project "$REPO" continuity-concentrator-mcp`.
- `output_shapes`: unittest stdout/stderr, direct JSON summary, MCP protocol
  messages over stdio, `continuity-bundle-response/v0`, and
  `continuity-reference-resolution-response/v0`.
- `exceptions`: this document does not run commands, install plugins, write
  marketplace files, register global MCP, or mark activation accepted.
- `non_goals`: global runtime configuration, unreviewed additional MCP tools, external adapters,
  generated artifact promotion, and final human acceptance. The separate
  daily-use CLI surface is documented in `docs/daily-development-use.md`.

Repository-profile internal domain: this profile applies only to repo-local
prototype use inside `/absolute/path/to/continuity-concentrator`.

Exception boundaries: commands are usage examples. Re-run verification before
making activation or publication claims.

## Usage Check Record Shape

Use this shape when recording a repo-local usage check:

Schema source: this document, section `Usage Check Record Shape`.

Versioned field/type contract: `repo-local-usage-check/v0`.

- `schema_version`: string, value `repo-local-usage-check/v0`.
- `check_id`: string.
- `check_status`: one of `pending`, `passed`, `failed`, or `stale`.
- `command_or_reference`: string.
- `stdout_summary`: string.
- `stderr_summary`: string.
- `exit_code`: integer or null when no command was run.
- `response_summary`: object or null.
- `evidence`: array of evidence objects.
- `pending_decision`: boolean.
- `error`: null or object with `code`, `message`, `details`, and `hint`.

This record is usage evidence only. It is not an activation decision and not
human acceptance.

## Outcome Envelope

Successful usage check shape:

- `schema_version`: `repo-local-usage-check/v0`.
- `check_status`: `passed`.
- `response_summary.ok`: true.
- `response_summary.schema_version`: `continuity-bundle-response/v0`.
- `error`: null.

Pending or not-run shape:

- `schema_version`: `repo-local-usage-check/v0`.
- `check_status`: `pending`.
- `exit_code`: null.
- `response_summary`: null.
- `pending_decision`: true when the next action would change runtime state.
- `error`: null.

Failed usage check shape:

- `schema_version`: `repo-local-usage-check/v0`.
- `check_status`: `failed`.
- `error.code`: string.
- `error.message`: string.
- `error.details`: object or array.
- `error.hint`: string next action.

## Evidence And Uncertainty

Evidence objects use:

- `evidence_source`: repo-local path, command output, MCP client result, or
  human decision record.
- `acquired_at`: ISO 8601 timestamp with timezone offset.
- `acquisition_method`: one of `file_read`, `command`, `mcp_client`,
  `tool_call`, or `manual_record`.
- `evidence_kind`: one of `file`, `test`, `direct_response`,
  `mcp_smoke`, `plugin_validator`, `codex_cli`, or `human_decision`.
- `summary`: short evidence summary.
- `inference_status`: one of `confirmed`, `inferred`,
  `pending_human_decision`, or `stale`.
- `pending_decision`: boolean.

Keep observed command output, inferred usability, human acceptance, and runtime
activation decisions separate.

## Command Output Boundary

For repo-local commands in this document:

- stdout: unittest result stream, direct JSON summary, plugin validator output,
  semantic-guard JSON, or MCP protocol messages depending on the command.
- stderr: process diagnostics, dependency errors, test failure diagnostics,
  usage errors, or MCP server diagnostics.
- exit code `0`: command succeeded.
- non-zero exit code: usage failure, dependency failure, validation failure,
  test failure, startup failure, or runtime failure.

For `continuity-concentrator-mcp`, stdout is not a human-readable output
contract. It is MCP protocol transport.

## Shallow Recovery Surface

- `context`: the MCP prototype can be inspected and smoke-tested from this
  checkout without installing or registering anything globally.
- `current_state`: repo-local `continuity_bundle` and read-only
  `resolve_references` behavior are implemented, schema-tested, fixture-backed,
  and exposed through a project-local MCP stdio server.
- `action`: run tests or direct response checks locally; use
  `docs/activation-decision.md` before changing Codex runtime state.
- `detail_refs`: `docs/mcp-deployment.md`,
  `docs/mcp-continuity-bundle-contract.md`,
  `docs/reference-resolution.md`,
  `docs/daily-development-use.md`,
  `examples/mcp/continuity_bundle.request.yaml`,
  `examples/mcp/continuity_bundle.response.yaml`,
  `examples/mcp/resolve_references.request.yaml`,
  `examples/mcp/resolve_references.response.yaml`,
  `docs/prototype-acceptance.md`, and
  `examples/decisions/activation-path.pending.record.yaml`.

## Entry Points

Project root:

```text
/absolute/path/to/continuity-concentrator
```

Python package entrypoint:

```toml
[project.scripts]
continuity-concentrator-mcp = "continuity_concentrator.mcp_server:main"
```

MCP tools:

```text
continuity_bundle
resolve_references
```

Canonical request fixture:

```text
examples/mcp/continuity_bundle.request.yaml
```

Canonical response fixture:

```text
examples/mcp/continuity_bundle.response.yaml
```

Reference resolver fixtures:

```text
examples/mcp/resolve_references.request.yaml
examples/mcp/resolve_references.response.yaml
```

## Verification Commands

Run all repo-local behavior and contract tests:

```sh
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
```

Validate the repo-local plugin package draft without installing it:

```sh
uv run --python 3.13 --with pyyaml python ${CODEX_HOME:-$HOME/.codex}/skills/.system/plugin-creator/scripts/validate_plugin.py plugins/continuity-concentrator
```

Validate the acceptance review bundle:

```sh
uv run --python 3.13 --project /absolute/path/to/semantic-guard semantic-guard validate-acceptance-bundle --file examples/acceptance/prototype.acceptance-review-bundle.json
```

## Direct Response Check

Use this when an agent needs to verify the deterministic response shape without
starting an MCP client:

```sh
uv run --python 3.13 python - <<'PY'
import json
from pathlib import Path
import yaml
from continuity_concentrator.bundle import build_continuity_bundle_response

root = Path.cwd()
request = yaml.safe_load((root / "examples/mcp/continuity_bundle.request.yaml").read_text(encoding="utf-8"))
response = build_continuity_bundle_response(request)
print(json.dumps({
    "ok": response["ok"],
    "schema_version": response["schema_version"],
    "bundle_ref": response["data"]["bundle_ref"],
    "manifest_ref": response["data"]["manifest_ref"],
    "detail_ref_count": len(response["data"]["detail_refs"]),
    "has_coherence_doc": "docs/coherence-policy.md" in response["data"]["detail_refs"],
    "has_usage_doc": "docs/repo-local-usage.md" in response["data"]["detail_refs"],
    "has_read_elision": "read_elision" in response["data"],
    "active_escalation_count": len(response["data"]["read_elision"]["active_escalation_refs"]),
}, sort_keys=True))
PY
```

Expected summary shape:

```json
{
  "active_escalation_count": 3,
  "bundle_ref": "examples/bundles/add-continuity-bundle-tool.bundle.yaml",
  "detail_ref_count": 17,
  "has_coherence_doc": true,
  "has_read_elision": true,
  "has_usage_doc": true,
  "manifest_ref": "examples/manifests/add-continuity-bundle-tool.manifest.yaml",
  "ok": true,
  "schema_version": "continuity-bundle-response/v0"
}
```

The direct check is not the MCP transport. It proves deterministic repo-local
selection and response shape only.

Representative direct-check verification:

- command: direct response check in this section.
- expected exit code: `0`.
- expected `response_summary.ok`: true.
- expected `response_summary.schema_version`:
  `continuity-bundle-response/v0`.
- expected `error`: null.

## MCP Stdio Use

From the repository root:

```sh
uv run --python 3.13 continuity-concentrator-mcp
```

From another working directory:

```sh
REPO=/absolute/path/to/continuity-concentrator
uv run --python 3.13 --project "$REPO" continuity-concentrator-mcp
```

These commands start an MCP stdio server. They are not human-facing CLI
commands. stdout is reserved for MCP protocol messages, and stderr is process
diagnostics.

Use `tests/test_continuity_bundle_tool.py` and
`tests/test_reference_resolver.py` as the executable smoke surfaces for
`list_tools` and both tool calls.

Representative MCP verification:

- `ContinuityBundleMcpSmokeTests.test_stdio_server_lists_and_calls_continuity_bundle`
  starts the stdio server, initializes a client session, lists tools, and calls
  `continuity_bundle`.
- `ContinuityBundleMcpSmokeTests.test_stdio_server_runs_from_project_path_without_repo_cwd`
  proves the `--project` invocation works outside the repository root.

## Expected Response Refs

For `examples/mcp/continuity_bundle.request.yaml`, the current deterministic
repo-local response should include:

- `bundle_ref`: `examples/bundles/add-continuity-bundle-tool.bundle.yaml`.
- `manifest_ref`: `examples/manifests/add-continuity-bundle-tool.manifest.yaml`.
- `node_refs`: `project.continuity-concentrator`,
  `area.model-foundation`, and `unit.continuity-bundle-tool`.
- `view_refs`: `view.schema-plus-inspection`.
- `debt_refs`: `debt.registration-and-skill-deployment`.
- `detail_refs`: `docs/activation-decision.md`,
  `docs/repo-local-usage.md`, `docs/prototype-acceptance.md`,
  `examples/acceptance/prototype.acceptance-review-bundle.json`, and
  `examples/decisions/activation-path.pending.record.yaml`.

## Stop Conditions

Stop before treating repo-local usage as proven when:

- unit tests fail.
- direct response check returns `ok: false`.
- response schema validation fails.
- plugin validator fails.
- `codex plugin list` already shows `continuity-concentrator` without an
  activation decision record explaining plugin installation.
- `codex mcp list --json` already shows `continuity-concentrator` without an
  activation decision record explaining global registration.
- the next intended action would write Codex runtime state and no activation path
  has been selected.

## Next Action

Use this guide for repo-local inspection only.

For runtime activation, read `docs/activation-decision.md` and update
`examples/decisions/activation-path.pending.record.yaml` only after the user
selects an activation path.
