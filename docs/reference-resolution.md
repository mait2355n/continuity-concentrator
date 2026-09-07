# Repo-Local Reference Resolution v0

Status: source-checkout implementation. Read-only. Human acceptance remains
pending.

This contract defines the additive `resolve_references` MCP tool and
`continuity-concentrator resolve-refs` CLI command. It exists so a caller can
keep full UUIDs and record bodies out of ordinary agent working context, then
retrieve only the required projection through a tool call.

It does not replace `continuity_bundle`. The bundle tool concentrates a
task-scoped recovery surface and can explicitly generate provisional artifacts.
Reference resolution performs per-item identity lookup only and never writes.

## Contract Profile

- `profile_schema_version`: `continuity-reference-resolution-profile/v0`.
- `repository_id`: `continuity-concentrator`.
- `public_surfaces`: `resolve_references` MCP, `resolve-refs` CLI, versioned
  request/response schemas, and literal fixtures.
- `commands`: the source-checkout CLI and MCP stdio commands shown below.
- `output_shapes`: `continuity-reference-resolution-response/v0` for both
  processed and whole-request failure outcomes.
- `exceptions`: this profile does not define a durable evidence record, global
  policy, external provider, installed-wheel surface, or runtime activation.
- `non_goals`: canonical-source mutation, identity creation, label search,
  merge, approval, audit, priority, and cross-repository discovery.

Repository-profile internal domain: this profile applies only to the named
repo-local corpus under this checkout. A source record is an indexed input; it
is not thereby an audit record or proof of correctness.

Exception boundary: if a caller persists resolver output as evidence, that
separate record must declare an ISO 8601 timestamp with timezone, evidence
source, inference status, pending-decision marker, and a shallow recovery
surface containing `context`, `current_state`, `action`, and `detail_refs`.
Those fields are deliberately absent from this transient lookup response.

## Meaning Boundary

- `entity_id` or the corpus record's canonical `id` is identity authority.
- A label is a readable hint. It is not identity and is not a label-only search
  key.
- A short handle identifies one source record in the current corpus profile.
  It is derived, non-durable, and not a replacement UUID.
- `resolved` means exactly one current source record matched. It does not mean
  current, correct, accepted, canonicalized across systems, or approved.
- `ref`, `candidate_ref`, and `derived_from` retain their authoring meaning.
  The resolver neither merges nor rewrites them.

Compact references use the `entity-reference-notation/v0` form:

```text
label・entity_id
```

Parsing splits at the rightmost `・`. Identity comparison uses only the right
side. A mismatching source label produces `label_hint_mismatch`; it does not
change which entity is selected. If the source has no label hint,
`label_hint_unverified` is returned instead of pretending a comparison was
possible.

## Corpus Profile

The v0 corpus is explicitly named:

```text
repo-local-canonical-examples/v0
```

It reads only selected, schema-versioned family directories under `examples/`:

- `fragments`
- `nodes`
- `relations`
- `views`
- `debts`
- `atlases`
- `folios`
- `folio_batches`
- `decisions`

The profile indexes only these identity locations:

- top-level `entity_id` when present;
- otherwise top-level `id`;
- top-level `decision_id` for the activation-decision family;
- `items[].id` for `continuity-debt/v0`, with `#items/<index>` retained in
  `source_ref`.

It does not recursively index every field named `id`. Task ids, bundle source
declarations, relation endpoints, missing-item ids, and nested generation input
ids are not promoted to canonical entities merely because their field is named
`id`.

Selected family roots must remain inside the checkout's regular `examples/`
tree, and selected files must be regular files inside their canonical family
directory. Symbolic-link escape, malformed text, non-mapping input, and schema
family mismatch fail the whole request before item resolution.

This corpus is not a workspace-wide provider registry. Cross-repository search,
external adapters, and arbitrary source paths are deferred.

## Handle Profile

The current handle profile is:

```text
source-qualified-sha256-base32-8/v0
```

The handle is derived from the corpus profile, canonical source locator, and
canonical identity. Example:

```text
@2egl53zp
```

Consequences:

- moving or removing the source can invalidate the handle;
- the same identity in two source records is still ambiguous by raw identity;
- a digest collision is `ambiguous_handle`, never an arbitrary selection;
- a well-formed handle absent from the current index is `stale_handle`.

`stale_handle` only says that the current profile has no match. It does not
claim that the handle definitely existed in an earlier snapshot.

## MCP Request

Schema: `continuity-reference-resolution-request/v0`.

```yaml
schema_version: continuity-reference-resolution-request/v0
tool: resolve_references
refs:
  - 参照解決器の例示実体・018f0d1a-7c1a-4b62-b7d3-1f61b90db5e2
source_scope:
  mode: repo_local
  include: [fragments]
projection:
  fields: [handle, label, kind, status]
  depth: 0
  item_limit: 10
constraints:
  result_limit: 20
```

`refs` preserves caller order. Each value is one of:

- an exact raw identity;
- a rightmost-delimited compact reference;
- a handle issued under the active handle profile.

An `@`-prefixed value is checked against both the handle and exact-identity
indexes. A non-handle-shaped value may still resolve as a raw identity. If a
handle-shaped value matches both namespaces, it returns `invalid_ref` with
`ambiguous_reference_syntax`; v0 never chooses precedence silently.

Defaults, when projection or constraints fields are omitted:

- `fields`: `handle`, `label`, `kind`, `status`;
- `depth`: `0`;
- `item_limit`: `10`;
- `result_limit`: `20`.

Virtual projection fields are:

- `handle`
- `label`
- `label_source`
- `entity_id`
- `kind`
- `status`
- `schema_version`
- `source_family`
- `source_ref`

If a source declares no label at the profile's allowed label locations, the
default `label` field is listed in `missing_fields`; the resolver never
substitutes the canonical identity as a display label. `label_source` then
reports `missing`.

Label lookup precedence is `label`, `title`, `name`, `subject.name`, then
`target.name`. `kind` uses a declared source `kind` when present; otherwise the
corpus profile supplies an explicit family value such as `atlas`, `folio_batch`,
or `decision`. It does not guess by trimming a plural family name.

Other fields are dotted paths into the selected source mapping, such as
`subject.name` or `record_surface.current_state`. Missing requested fields are
listed in `missing_fields`; they do not disappear silently.

Full identity is deliberately opt-in:

```yaml
projection:
  fields: [handle, entity_id, source_ref]
```

## Projection Bounds

Scalar projected values are returned directly. Mapping and sequence values use
a bounded envelope:

```json
{
  "$type": "array",
  "$item_count": 2,
  "$truncated": true,
  "$value": ["first selected item"]
}
```

- `depth: 0` returns container type/count/truncation metadata without
  `$value`.
- An empty container at `depth: 0` reports `$truncated: false` because no member
  was omitted.
- Higher depth includes at most that many nested container layers.
- `item_limit` bounds members at every projected container layer.
- This depth is value-projection depth. It is not relation or graph traversal.
- `result_limit` bounds requested references. Excess is rejected as
  `result_limit_exceeded`; v0 never truncates the batch silently.

## MCP Response

Schema: `continuity-reference-resolution-response/v0`.

A schema-valid request returns `ok: true` even when some items do not resolve.
`data.resolution_status` is `complete`, `partial`, or `unresolved`. Each result
uses `input_index` rather than echoing the full input reference.

Item status values:

- `resolved`
- `not_found`
- `stale_handle`
- `ambiguous_identity`
- `ambiguous_handle`
- `invalid_ref`

Ambiguous identity may return current candidate handles so the caller can
inspect individual source records without treating the duplicate declarations
as one entity.

Whole-request failure codes include:

- `input_schema_invalid`
- `result_limit_exceeded`
- `source_profile_invalid`
- `source_family_missing`
- `source_load_failed`
- `source_family_mismatch`
- `source_scope_violation`
- `response_generation_invalid`

Whole-request failures use `ok: false`, `data: null`, and the versioned error
object. No resolver mode writes files.

The stable whole-request error object has these fields:

- `code`: machine-readable failure code;
- `message`: concise human-readable reason;
- `detail`: structured failure details;
- `hint`: an explicit next action.

Error details are JSON-safe. YAML-native scalars that are not JSON primitives,
such as an unquoted date in a malformed `schema_version`, are rendered as
strings rather than breaking CLI or MCP serialization.

Item-level resolution failures are processed results, not whole-request
errors. They retain `resolution_status`, `data: null`, `warnings`,
`missing_fields`, and structured `detail` at the caller's `input_index`.

Fixtures:

- `examples/mcp/resolve_references.request.yaml`
- `examples/mcp/resolve_references.response.yaml`
- `examples/fragments/reference-resolution-demo.yaml`

## CLI

From the source checkout:

```sh
uv run --locked --offline --python 3.13 continuity-concentrator resolve-refs \
  '参照解決器の例示実体・018f0d1a-7c1a-4b62-b7d3-1f61b90db5e2' \
  --include fragments
```

Opt in to the canonical identity or a source field:

```sh
uv run --locked --offline --python 3.13 continuity-concentrator resolve-refs \
  '@2egl53zp' \
  --include fragments \
  --field handle \
  --field entity_id \
  --field subject.name
```

CLI stream and exit contract:

- complete processed response: JSON on stdout, exit `0`;
- partial or unresolved processed response: JSON on stdout, exit `3`;
- invalid request or source-level failure: JSON error response on stderr, exit
  `1`;
- argparse usage failure: diagnostics on stderr, exit `2`.

## Evidence Boundary

The current acceptance scope is the local source checkout. Direct core, CLI
subprocess, MCP wrapper, and MCP stdio paths are tested from that checkout.
The full suite is observed on the declared minimum Python 3.11 as well as the
primary Python 3.13 development runtime on macOS arm64.

The current wheel is not an accepted artifact: repository schemas and examples
are not packaged into it. No installed-wheel or global MCP availability claim
follows from source-checkout tests. The dependency contract is restricted to
`mcp>=1.12.0,<2` because this implementation uses the v1 `FastMCP` import
surface.

## Non-Goals

- No label-only identity lookup.
- No automatic candidate confirmation or entity merge.
- No UUID creation, update, deletion, or canonical-source mutation.
- No persistent handle table, database, cache, or session authority.
- No cross-repository or general dialogue-history scan.
- No audit, priority, authority, execution, or human-acceptance decision.
- No implicit plugin installation or global MCP registration.

Representative verification:

```sh
uv run --locked --offline --python 3.13 --extra test python -m unittest \
  tests.test_reference_resolver tests.test_example_artifacts -v
uv run --locked --offline --python 3.13 --extra test python -m unittest discover -s tests -v
uv run --locked --offline --python 3.11 --extra test python -m unittest discover -s tests -v
```
