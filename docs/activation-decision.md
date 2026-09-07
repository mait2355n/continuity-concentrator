# Activation Decision

Status: pending human decision.

This document is for choosing whether and how to activate the Continuity
Concentrator prototype in Codex runtime state.

It does not perform activation.

## Document Profile

Repository-profile shape: profile schema_version, repository id, public
surfaces, commands, output shapes, exceptions, and non-goals.

Repository-profile internal domain: this profile applies only to activation
decisions inside the `continuity-concentrator` repository.

- `profile_schema_version`: `continuity-activation-decision/v0`.
- `repository_id`: `continuity-concentrator`.
- `public_surfaces`: activation decision record, command shapes, stop conditions, and post-activation checks.
- `commands`: `codex plugin marketplace add`, `codex plugin add`, `codex mcp add`, `codex mcp remove`, `codex plugin list`, and `codex mcp list --json`.
- `output_shapes`: `activation-decision-record/v0`, command stdout/stderr/exit
  status, MCP `continuity-bundle-response/v0`, and MCP
  `continuity-reference-resolution-response/v0`.
- `exceptions`: this document does not execute commands, write global config, create a marketplace, or mark a path accepted.
- `non_goals`: silent activation, external adapters, automatic generated artifact promotion, and final human acceptance.

Exception boundaries: command shapes are examples for the selected path only.
They are not approval to run every command in this document.

Profile schema_version is `continuity-activation-decision/v0`; this document
does not define global Codex behavior outside this repository.

## Purpose

The remaining decision is not whether the prototype exists. It does.

The remaining decision is whether to:

- keep using the repo-local MCP server and plugin package draft.
- install the repo-local plugin through a marketplace or other Codex plugin flow.
- run global MCP registration separately.
- defer runtime activation.

## Current State

- project-local MCP server: implemented and smoke-tested.
- project-local skill: implemented.
- repo-local plugin package draft: implemented and validator-tested.
- generated artifact promotion: manual in v0.
- global MCP registration: not performed.
- plugin installation: not performed.
- marketplace entry: not created.
- external adapters: not added.

## Shallow Recovery Surface

- `context`: Continuity Concentrator has a tested repo-local MCP server,
  project-local skill, and repo-local plugin package draft.
- `current_state`: runtime activation is not performed; the decision is pending.
- `action`: select one activation path or defer.
- `detail_refs`: `docs/plugin-package.md`, `docs/mcp-deployment.md`,
  `examples/fragments/decision.activation-path-pending-v0.yaml`,
  `examples/decisions/activation-path.pending.record.yaml`, and
  `examples/debts/add-continuity-bundle-tool.debt.yaml`.

## Decision Record Shape

Use this shape when recording the final activation decision:

Schema source: this document, section `Decision Record Shape`.

Versioned field/type contract: `activation-decision-record/v0`.

- `schema_version`: string, value `activation-decision-record/v0`.
- `decision_id`: string.
- `decision_owner`: string, normally `human`.
- `selected_path`: one of `repo_local_only`, `install_plugin`,
  `global_mcp_only`, `defer`, or null while `decision_status: pending`.
- `decision_status`: one of `pending`, `accepted`, `deferred`, `rejected`, `executed`, `rolled_back`.
- `basis`: array of evidence refs.
- `commands_to_run`: array of command strings, empty when no command is selected.
- `commands_executed`: boolean.
- `post_activation_checks`: array of command strings.
- `rollback`: array of command strings or manual rollback notes.
- `residual_risk`: array of strings.
- `record_surface`: object with `context`, `current_state`, `action`, and `detail_refs`.
- `evidence`: array of objects with `evidence_source`, `acquired_at`,
  `evidence_kind`, `summary`, and `inference_status`.
- `pending_decision`: boolean.
- `error`: null or object with `code`, `message`, `details`, and `hint`.

Do not mark `commands_executed: true` unless the commands were actually run.

Evidence timestamps use ISO 8601 strings with timezone offsets. Until the user
selects a path, use `pending_decision: true` and
`inference_status: pending_human_decision`.

## Evidence And Uncertainty

Keep evidence, inference, and human decision separate.

- `evidence_source`: repo-local path, command output, or user decision record.
- `acquired_at`: ISO 8601 timestamp with timezone offset.
- `evidence_kind`: one of `file`, `test`, `plugin_validator`, `codex_cli`,
  `semantic_guard_audit`, or `human_decision`.
- `summary`: short evidence summary.
- `inference_status`: one of `confirmed`, `inferred`,
  `pending_human_decision`, or `stale`.
- `pending_decision`: boolean.

Current activation state uses:

- `pending_decision: true`.
- `inference_status: pending_human_decision`.
- no selected activation path.

Only a user-selected path plus recorded command evidence can change this from
`pending_human_decision` to `confirmed`.

Decision success shape:

- `schema_version`: `activation-decision-record/v0`.
- `decision_status`: `accepted`, `deferred`, `executed`, or `rolled_back`.
- `selected_path`: selected activation path.
- `error`: null.

Decision failure or blocked shape:

- `schema_version`: `activation-decision-record/v0`.
- `decision_status`: `pending` or `rejected`.
- `selected_path`: null or the rejected path.
- `error.code`: string.
- `error.message`: string.
- `error.details`: object or array.
- `error.hint`: string next action.

## Command Output Boundary

This document references commands but does not run them.

For future command execution:

- stdout: command result, JSON output when `--json` is used, or human-readable
  CLI result otherwise.
- stderr: process diagnostics, usage errors, dependency failures, or runtime
  failure details.
- exit code `0`: command succeeded.
- non-zero exit code: usage failure, dependency failure, runtime failure,
  rejected input, unavailable marketplace, unavailable plugin, or failed MCP
  registration.

Capture the exact command, stdout, stderr summary, exit code, and timestamp in
the final activation decision record.

## Options

### A. Keep Repo-Local Only

Use when the prototype should remain reviewable and runnable from this checkout
without changing Codex runtime configuration.

Effects:

- no global config write.
- no plugin install.
- no global MCP registration.
- future sessions must open this repository or be pointed at it.

Verification:

```sh
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
uv run --python 3.13 --with pyyaml python ${CODEX_HOME:-$HOME/.codex}/skills/.system/plugin-creator/scripts/validate_plugin.py plugins/continuity-concentrator
```

### B. Install Plugin

Use when Codex should load the continuity skill and MCP config through a plugin
install path.

Effects:

- changes Codex runtime state.
- may require a marketplace entry or another configured plugin source.
- should be tested in a new thread after install.

Command shape, not executed here:

```sh
codex plugin marketplace add <marketplace-root>
codex plugin add continuity-concentrator@<marketplace-name>
codex plugin list
```

Before running those commands, decide the marketplace path and ensure it points
at `plugins/continuity-concentrator/`.

### C. Global MCP Only

Use when Codex should expose the MCP server globally without installing the
plugin package.

Effects:

- changes global MCP configuration.
- does not install the skill.
- may be useful for direct tool testing but is weaker than the plugin path for
  skill plus tool integration.

Command shape, not executed here:

```sh
REPO=/absolute/path/to/continuity-concentrator
codex mcp add continuity-concentrator -- uv run --python 3.13 --project "$REPO" continuity-concentrator-mcp
codex mcp get continuity-concentrator --json
```

Rollback shape:

```sh
codex mcp remove continuity-concentrator
```

### D. Defer

Use when the source package is sufficient for now and runtime activation should
wait for a later decision.

Effects:

- no config write.
- no new runtime capability.
- the open continuity debt remains open.

## Stop Conditions

Stop before activation when:

- the user has not explicitly selected an activation path.
- the marketplace root or marketplace name is unknown.
- the repository path has moved since `.mcp.json` was written.
- plugin validator fails.
- unit tests fail.
- the expected rollback command is not known.

## Post-Activation Checks

After any runtime activation, run checks matching the selected path:

```sh
codex plugin list
codex mcp list --json
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
```

For plugin installation, start a new Codex thread before treating newly loaded
skills or MCP tools as available.

Representative pre-activation verification:

- plugin validator passes for `plugins/continuity-concentrator`.
- unit tests pass with `python -m unittest discover -s tests -v`.
- `codex mcp list --json` does not list `continuity-concentrator` before global registration.
- `codex plugin list` does not list `continuity-concentrator` before plugin install.

## Current Recommendation

Do not activate silently.

The next required action is a human decision selecting one path from this
document.

The current machine-readable pending record is
`examples/decisions/activation-path.pending.record.yaml`.
