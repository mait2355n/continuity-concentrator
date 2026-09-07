# 再開時の次行動（2026-08-30）

状態: `actions_1_2_implemented_bounded`。repo-local prototype の人間受理と runtime 活性化は未決定である。

## 復帰面

- `context`: 継続資料を task 単位へ濃縮し、必要時だけ深読へ昇格する prototype の残作業。
- `current_state`: repo-local CLI、MCP、skill、plugin draft は存在する。2026-09-01 に Python 3.13 で114試験が成功した。許可済み `docs/` / `examples/` の mtime 鮮度門と task-local escalation は実装済みである。2026-08-30 観測では plugin validator も成功し、Codex の plugin 一覧と MCP 一覧に `continuity-concentrator` は無かったが、この二つの runtime 観測は今回再実行していない。
- `action`: action 1/2 の有界保証を人間が査読できる形で保ち、action 3 の残る plugin/runtime/target-environment 証拠を更新してから活性化経路を選ぶ。
- `detail_refs`: `docs/prototype-acceptance.md`、`docs/activation-decision.md`、`docs/overall-assessment-2026-07-11.md`、`docs/coherence-policy.md`、`docs/read-elision.md`。
- `observed_at`: 2026-09-01（Python 3.13 全試験。個々の命令の壁時計時刻は実行出力にのみ残す）。plugin/runtime 一覧は2026-08-30の既存観測であり、今回の現在確認ではない。
- `evidence_source`: 局所資料、Python 3.13での114試験、MCP stdio の current/stale 対照、task-local escalation の正負例と mutation challenge。plugin validator、`codex plugin list` 及び `codex mcp list --json` は既存証拠のみ。
- `inference_status`: 114試験と有界検出挑戦は時点付き観測事実。`src/` 鮮度、hash/revision、wheel、global MCP、installed plugin、実案件 pilot、人間受理は未検証または未決定である。
- `decision_evidence`: 上記資料、再実行する受理証拠及び runtime 一覧。
- `unresolved_decision_management`: 下表で `owner`、`needed_for`、`blocking_status`、`next_action`、`review_at`、解決条件及び証拠を管理する。

## 2026-09-01 実施内容と証拠

- current authority は exact task-matched bundle/manifest pair、historical snapshot は `docs/prototype-brief-2026-06-25.md` と分類した。
- bundle の timezone-aware `generated_at` を既存 v0 内の checked-at marker として使い、要求の `source_scope` が許す canonical `docs/` / `examples/` 依存の mtime が後発なら、既存 `artifact_constraints_unsatisfied` で通常成功を止める。
- activation、`generate_missing`、selected stale/conflict/overlap relation、selected debt の関連を固定規則で解決し、必要 escalation の欠落と無関係 activation/generation escalation の混入を成功前に拒む。
- `continuity-concentrator-mcp` stdio で current control は成功し、source mtime だけを marker 後へ動かした known-bad は構造化停止した。無関係 activation、required ref 欠落は独立期待値と mutation challenge で拒否を観測した。
- `uv run --locked --offline --python 3.13 --extra test python -m unittest discover -s tests -q` は 2026-09-01 に `Ran 114 tests ... OK`。
- 保証は source checkout の許可済み docs/examples mtime と repo-local MCP 経路までである。`src/`、content hash、clock skew、cross-repository revision、wheel、global runtime、installed plugin、target environment、人間受理へは外挿しない。

## 行動順序

### 1. 自動鮮度判定を閉路にする（有界実装済み）

current authority と historical snapshot を分類し、source revision、hash、mtime、明示版など、採用する鮮度標識を決める。source が変わった時は node、manifest、bundle、acceptance evidence の少なくとも一つが stale を露出し、古い current-state claim を通常成功として返さないようにする。

完了条件:

- 既知良品では現行状態を返す。
- source だけを変更した既知不良では、公開 CLI/MCP 経路が stale または構造化された停止を返す。
- 鮮度標識が無い資料を推測で current に昇格しない。
- 既存106試験を114試験へ増やし、上記の非同値な既知不良が意図した検査を実際に失敗させる。

現在状態: 許可済み docs/examples の mtime 範囲では満たした。`src/`、hash/revision、clock skew は次の版設計門であり、本 action の一般完了とは称さない。

### 2. Read Elision の昇格を task-local にする（実装済み）

固定の activation 参照を全 task の active escalation にせず、選択 target、selected refs、pending decision の関連を解決してから深読へ昇格する。無関係な task は `safe_without_detail_read` またはそれに相当する状態へ到達できなければならない。

完了条件:

- activation と無関係な task では activation 文書が active escalation にならない。
- activation、生成、失効候補へ関係する task では必要な参照が欠落しない。
- 無関係参照を混ぜた既知不良と、必要参照を落とした既知不良の双方を公開経路で検出する。

現在状態: activation/generation/stale relation/debt の固定規則、無関係 task の空 escalation、required-ref 欠落と unrelated-ref 混入の拒否を試験した。一般的な意味関連度推論ではない。

### 3. 受理証拠を現在版へ更新する

単体試験、plugin validator、project-local MCP smoke、CLI、生成物の no-overwrite/rollback、鮮度と task-local escalation の既知不良を再実行する。命令、版、観測時刻、終了符号、証拠位置を `docs/prototype-acceptance.md` と acceptance bundle の改訂候補へ結び付ける。

完了条件:

- source checkout、公開 CLI/MCP、plugin package draft の証拠層が区別される。
- wheel、global MCP、installed plugin、実案件 pilot の未検証を下位試験から補完しない。
- exact candidate の acceptance bundle が検証を通り、`final_human_decision.status` は人間判断まで `pending` のままである。

### 4. 人間判断を二つに分けて記録する

1. prototype を `accept`、`request_revision`、`defer`、`reject` のどれにするか。
2. runtime を `repo_local_only`、`install_plugin`、`global_mcp_only`、`defer` のどれにするか。

prototype の受理と runtime 活性化を同じ判断にしない。活性化を選んだ場合だけ、`docs/activation-decision.md` の命令、事後確認、rollback を実行記録へ残す。

## 未決定

| 対象 | owner | needed_for | blocking_status | next_action | review_at | 解決条件 | evidence |
| --- | --- | --- | --- | --- | --- | --- | --- |
| current-state の正本と鮮度標識 | maintainer、最終確認は人間 | prototype 受理 | `implemented_bounded` | docs/examples mtime 境界を査読し、`src`/hash/revision 拡張の要否を別途判断 | action 3 証拠更新時 | 許可済み dependency の後発 mtime が通常成功を止める | `docs/coherence-policy.md`、MCP stdio current/stale 対照 |
| task-local escalation の関連規則 | maintainer | prototype 受理 | `implemented_bounded` | 固定 ref/term 規則の受理可否を査読 | action 3 証拠更新時 | 必要参照だけが task ごとに昇格し、欠落・混入が停止する | `docs/read-elision.md` と公開経路/mutation 試験 |
| prototype の最終受理 | 人間 | `accepted` 状態 | `blocking_completion` | 更新済み証拠を読む | 行動1〜3の完了後 | 明示的な受理判断記録がある | `docs/prototype-acceptance.md` と acceptance bundle |
| runtime 活性化経路 | 人間 | runtime 設定変更 | `blocking_runtime_only` | prototype 判断後に経路を選ぶか保留 | prototype 判断の直後 | 選択経路と rollback が記録される | `docs/activation-decision.md` と活性化前後の runtime 一覧 |

## 非目的と停止条件

- この文書だけを根拠に plugin install、global MCP 登録、generated artifact の昇格を行わない。
- 自動鮮度または task-local escalation の既知不良が検査をすり抜ける間は、一般利用可能と呼ばない。
- runtime 一覧が観測記録と異なる、試験か validator が失敗する、rollback が不明な場合は活性化前に止める。

## 再開時の最初の確認

```sh
cd /absolute/path/to/continuity-concentrator
uv run --locked --offline --python 3.13 --extra test python -m unittest discover -s tests -q
codex plugin list
codex mcp list --json
```
