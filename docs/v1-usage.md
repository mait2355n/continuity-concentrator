# v1 利用手順

対象は、ローカル UTF-8 原資料と JSON/YAML 継続記録を用い、別の担当や次のセッションへ仕様・判断・根拠・残件を渡す人間とエージェント。公開入出力の詳細は [v1 契約](v1-contract.md)、Codex からの利用は [プラグイン手順](plugin-package.md)、既存資料の移行と保全・復元は [v1 移行手順](v1-migration.md)を参照する。

## 導入と保存先

既存の理解記録を選び直し、変更後に訂正する場合は [理解記録の選択と訂正](code-maintenance.md) を使う。`search --view index`、`source-changes`、`update` により、候補選択や部分訂正のために全記録を読み直す必要を減らせる。以下の `capture` による全記録保存も引き続き使える。

Python 3.11 以上が必要。配布された wheel を、実際のファイルの絶対パスで指定する。

```sh
uv tool install /absolute/path/to/continuity_concentrator-0.3.0-py3-none-any.whl
continuity-concentrator --help
continuity-concentrator-mcp --help
```

checkout から使う場合は、以下の `continuity-concentrator` を `uv run --python 3.13 --project /absolute/path/to/continuity-concentrator continuity-concentrator` に置き換える。配布物を自分で作る場合は checkout で `uv build` を実行する。CLI/MCP は同じ `service.py` を呼ぶ。

台帳を使う CLI は各コマンドの `--store DIRECTORY`、省略時は `CONTINUITY_STORE` を使う。どちらもなければ失敗する。作業ディレクトリから台帳を推測しない。保存先には `register.sqlite3` を置き、初期化以外の操作は未作成の台帳を勝手に作らない。

発言記録だけで[未決の相談を再開する](consultation.md)場合、CLI の `resume-consultation` は指定した JSON だけを読み、保存先の設定も初期化も要らない。

実利用の設定例は以下。`project-add` は既存の絶対ディレクトリをプロジェクト ID へ結び付けるため、対象プロジェクトのルートで実行する。

```sh
export CONTINUITY_STORE="$HOME/.local/share/continuity-concentrator"
continuity-concentrator init
continuity-concentrator project-add --project my-project --root "$PWD"
continuity-concentrator projects
```

一つの台帳へ複数プロジェクトを登録できる。プロジェクト ID は検索境界、`root` は原資料の読取境界だ。`scope` は記録の分類で、ファイルアクセス権ではない。

引継ぎに参考語を添えるときは `bundle --guide` を使う。[共通語彙の案内](guidance.md)は原文、制約、未決の事項と別に返る。

## 文章を先に残す

本文だけなら `continuity-concentrator note --project my-project --text '水の音だけ覚えている。'` で保存できる。後でその一文の UUID を指定して `dependents` を使うと、そこから派生した記録を調べられる。[原文、訂正、依存関係の一巡](notes-and-uses.md)で試せる。

## 保存から訂正までの一巡

以下は使い捨ての例。既存資料を変更せず、一時ディレクトリに原資料と台帳を作る。各コマンドは同じシェルで順に実行する。

```sh
cc_demo=$(mktemp -d)
mkdir "$cc_demo/project"
export CONTINUITY_STORE="$cc_demo/store"
continuity-concentrator init
continuity-concentrator project-add --project demo --root "$cc_demo/project"
cat > "$cc_demo/project/spec.md" <<'TEXT'
# 保存処理
更新時は取得済みの改訂番号を指定する。
競合時は最新の内容を読み、変更を組み直す。
TEXT
```

### 原資料を取り込む

対象パターンは root からの相対パスで指定し、シェルの展開を避けるため引用符で囲む。

```sh
continuity-concentrator ingest --project demo --include 'spec.md' --dry-run
continuity-concentrator ingest --project demo --include 'spec.md'
```

`--include` と `--exclude` は繰り返せる。既定で隠し項目、および `node_modules`、`__pycache__`、`build`、`dist`、`venv`、`target`、`coverage`、`vendor` の各ディレクトリを除外し、除外理由を返す。root 以下のシンボリックリンクは拒否する。絶対パス、`..`、非 UTF-8、通常ファイル以外、1 MiB を超える原資料、読み取り中に変わる原資料も拒否する。

`--dry-run` は実際に対象を列挙・読取し、`paths`、`excluded`、`would_write`、`unchanged` を返すが台帳へ保存しない。通常取込は原文、相対位置、観測時刻、SHA-256 を保存する。同じ source の位置と内容なら改訂を増やさず、内容変更なら旧版を残す。同じ内容が別の位置にあっても同一実体へ統合しない。

取込直後の `source` 記録は `draft`。浅い面は文字通りの抜粋であり、検証済みの要約ではない。

再取込では、scope、追加した契約・関係・不確実性を保持する。本文や浅い記録面を手書きで変更したsourceは、原文が変わった時に `source_customized` で止める。その記録は根拠を確認し、`capture --expect` で明示訂正する。移動・再取込はoriginと一致する根拠を照合し、不明・複数一致は拒否する。

### 作業用の復帰記録を書く

人間またはエージェントが、作業に必要な意味、契約、残る不確実性を記述する。`capture` は入力 JSON/YAML を検証し、`evidence: [{path: ...}]` があれば保存前に原資料の写しを採る。

```sh
cat > "$cc_demo/spec-record.json" <<'JSON'
{
  "schema_version": "continuity-record/v1",
  "entity_id": "ba65cc10-2301-4b28-ae91-4fd99bc42201",
  "label": "更新競合の扱い",
  "kind": "specification",
  "status": "draft",
  "scope": "storage/update",
  "record_surface": {
    "context": "別担当が同じ記録を更新する保存処理。",
    "current_state": "原資料は改訂番号の指定と競合後の再読を要求している。",
    "action": "実装の競合時の動作を確認し、確認結果を記録する。",
    "detail_refs": ["spec.md"]
  },
  "body": "原資料の要求と実装の動作を別々に確認する。",
  "contracts": ["取得した改訂番号と一致する場合だけ更新する。"],
  "uncertainty": [{"kind": "unverified", "claim": "実装がこの要求を満たすかは未確認。"}],
  "evidence": [{"path": "spec.md"}],
  "required": true,
  "author": "demo-author"
}
JSON
continuity-concentrator capture --project demo --file "$cc_demo/spec-record.json"
```

新規記録の `entity_id` は省略すると UUID を生成する。`schema_version` の省略時は `continuity-record/v1`、`status` の省略時は `draft`。更新には同じ UUID を使う。表示名の一致、原文のハッシュ一致、位置の一致だけで実体同一性を決めない。

種別は `source`、`specification`、`decision`、`evidence`、`task`、`debt`、`note`。状態は `draft`、`inferred`、`confirmed`、`open`、`resolved`、`superseded`。確認待ちは `uncertainty` に `missing` / `inferred` / `conflicting` / `unverified` と具体的な主張を書く。未解消の持越しは `kind: debt` として、残件と次行動を保存する。

### 検索して束を読む

```sh
continuity-concentrator search --project demo --query '競合' --scope storage
continuity-concentrator bundle --project demo --task '更新処理を再開する' \
  --scope storage --ref ba65cc10-2301-4b28-ae91-4fd99bc42201 \
  --require-kind specification --max-bytes 32768
```

検索は表示名、タグ、復帰面、契約、本文の字句照合で、選択理由を返す。`scope` は空の全体記録、指定対象、スラッシュ区切りの祖先と子孫を含む。意味的な網羅検索ではないので、既知の必須記録は `--ref` や `required: true` で明示する。`--require-kind` は選ばれた範囲に種別があるかを調べ、不足を記録する。

束の `records` に浅い復帰本文、契約、不確実性、根拠の位置とハッシュ、関係、鮮度、選択理由が入る。長い本文と根拠原文は入らない。`concentrated_context` は本文を重複させず、束内の `record_surface` 位置を指す。

`manifest` の `consulted`、`omitted`、`missing`、`inferred`、`unresolved`、`stale_candidates`、`conflicts`、`debt` を読んで、今回の判断に不足する部分を特定する。`read_elision.active_reasons` に不足や失効があれば、対応する詳細を読む。`supported` でも原資料の編集や仕様・判断の変更前には再読する。浅い面は現況、不確実性、次行動を把握する入口だ。

### 必要な部分だけ読む

```sh
continuity-concentrator resolve --project demo ba65cc10-2301-4b28-ae91-4fd99bc42201 \
  --field revision --field status --field uncertainty
continuity-concentrator read --project demo ba65cc10-2301-4b28-ae91-4fd99bc42201 \
  --body --start-line 1 --line-count 20
continuity-concentrator read --project demo ba65cc10-2301-4b28-ae91-4fd99bc42201 \
  --evidence-index 0 --start-line 1 --line-count 20
continuity-concentrator read --project demo ba65cc10-2301-4b28-ae91-4fd99bc42201 \
  --stored-source --evidence-index 0 --revision 1 --start-line 1 --line-count 20
```

| 読取指定 | 返すもの |
|---|---|
| `resolve --field ...` | 最新記録の指定項目。根拠は原文を除くメタデータ |
| `read REF` | 保存済み記録全体。既定は最新版、`--revision N` で旧版 |
| `read REF --body` | 保存済み本文の行範囲 |
| `read REF --evidence-index N` | 現在の原資料の行範囲。N は 0 起点。保存ハッシュと再比較する |
| `read REF --stored-source --evidence-index N` | 保存時の根拠原文の行範囲。現在の原資料が消えていても読める |

原資料が変わっていれば現在資料の読取は既定で失敗する。変化を調べるために `--allow-changed` を指定すると、変更状態と保存時・現在の両ハッシュを伴う抜粋を返す。保存済み原文の読取は `not_live_source: true` であり、現在も有効とは扱わない。`truncated` / `next_line` があれば次の行範囲を要求する。途中の一行が予算に収まらなければ予算を増やす。

返された `@` で始まる短縮取手は同じ台帳内の読取に再利用できる。永続参照には UUID、表示と併記する場合は `表示名・UUID` を使う。名前だけでは解決しない。取手は台帳に依存し、別台帳へ持ち込む識別子ではない。

表示名が別の記録の短縮取手と同じでも、`read`、`history`、`resolve`、`bundle`、`source-changes` は末尾の「・UUID」で対象を選ぶ。表示名だけを切り出すと別の記録を指し得る。訂正には読んだ案件、UUID、改訂番号を確かめて使う。

### 作業結果や訂正を戻す

最新の保存内容を読み、必要な項目だけ編集して全記録を再送する。`capture` は差分パッチではないため、省略項目を元の値から自動補完しない。例では実装の未確認状態を保ち、次行動を具体化する。

```sh
continuity-concentrator read --project demo ba65cc10-2301-4b28-ae91-4fd99bc42201 \
  > "$cc_demo/saved-record.json"
python3 - "$cc_demo/saved-record.json" "$cc_demo/correction.json" <<'PY'
import json, sys
from pathlib import Path
saved = json.loads(Path(sys.argv[1]).read_text())
assert saved["ok"], saved["error"]
record = saved["data"]["record"]
record["record_surface"]["action"] = "二つの担当が同じ版から更新する競合例を確認する。"
Path(sys.argv[2]).write_text(json.dumps(record, ensure_ascii=False), encoding="utf-8")
print("expected revision:", record["revision"])
PY
continuity-concentrator capture --project demo --file "$cc_demo/correction.json" --expect 1
continuity-concentrator history --project demo ba65cc10-2301-4b28-ae91-4fd99bc42201
continuity-concentrator bundle --project demo --task '次回の競合確認を再開する' \
  --ref ba65cc10-2301-4b28-ae91-4fd99bc42201
```

`--expect 1` はこの例の取得版。実運用では取得結果の `revision` を使う。別担当が先に更新していれば競合となり保存しない。最新版を読み、両方の変更を見て訂正を作り直す。旧版は不変のまま残る。同じ内容の再送は、期待版も最新と一致する場合だけ改訂を増やさずに成功する。

根拠や依存先を再確認した場合に限り、`--refresh-evidence` / `--refresh-relations` を指定する。前者は現在の原資料の写し、後者は現在の依存先改訂番号へ更新する。単に失効表示を消すために使わない。確認した主張を `confirmed` とするか、残件を `resolved` とするかは記録作成者の判断で、工具は自動昇格しない。

複数記録を一つの取引で保存する場合は `capture --file` に配列を渡せる。複数の既存記録の更新は `request --operation capture --file` に `{project_id, record: [...], expected_revisions: {UUID: revision}}` を渡す。一件でも失敗すれば全件を保存しない。

## 依存、鮮度、衝突

`relations` には `depends_on`、`derived_from`、`conflicts_with`、`supersedes`、`candidate_ref` を記述できる。例えば確認済み依存を保存する入力は以下の形だ。参照先の UUID は実際に読んだ記録へ置き換える。

```json
{"type": "depends_on", "ref": "更新競合の扱い・ba65cc10-2301-4b28-ae91-4fd99bc42201", "revision": 2}
```

`revision` を省略すると `capture` 時点の参照先改訂を記録し、参照先がなければ `null` が残る。`depends_on` / `derived_from` の参照先が変更・置換された、版が未固定、または参照先の根拠が古い場合は、束に依存元の失効候補を伝える。`candidate_ref` は候補のままで依存関係として展開しない。新記録から `supersedes` を明示すると旧記録に代わる記録を選び、置換経路も残す。

```sh
continuity-concentrator check --project demo
```

`check` は台帳の整合性と現在のローカル原資料を調べる。登録された根拠がなければ `unverified`、原資料の変更・消失・読取不能は個別状態として返す。登録ルート自体がなくても保存済みの束は読めるが、根拠は `source_root_invalid` による読取不能となる。原資料の生読取や再取込には明示的な `relocate` が必要だ。確認は台帳の状態を更新しない。自然文の未知の矛盾、未記載の依存、外部サイトの更新、原資料自体の誤りは自動検出の範囲外だ。

## 予算と失敗の扱い

`search` / `bundle` / `resolve` / `read` / `history` の `--max-bytes` は、512〜4194304、既定32768。成功応答の envelope 全体を `ensure_ascii=False`、キー順整列、空白なしの正規 JSON にした UTF-8 バイト数で計数する。CLI の末尾改行と MCP の転送用外枠は計数外。トークン数や会話全体の消費量の上限ではなく、失敗応答自体の大きさもこの成功予算には縛られない。

束は必須参照、対象範囲の `required` 記録、未解決・衝突・持越しと必要な依存を保持する。任意記録の省略は `manifest.omitted` へ残る。固定目録と必須内容が収まらなければ `budget_too_small` となる。予算を増やすか、実際の作業に合わせて対象を狭める。不確実性を削って成功に見せない。

v1 の標準出力は `continuity-result/v1` の JSON 一件。

```json
{"schema_version":"continuity-result/v1","ok":false,"operation":"read","data":null,"error":{"code":"budget_too_small","message":"...","detail":{},"hint":"..."}}
```

CLI 終了符号は成功0、運用上の失敗1、引数構文エラー2。構文エラーの案内は標準エラーへ出る。`ok` を確認してから `data` を使い、束では併せて目録を確認する。

## MCP から使う

保存先はサーバー起動時に固定する。個別の工具引数から別の台帳を指定できない。

```sh
continuity-concentrator-mcp --store /absolute/path/to/store
```

`CONTINUITY_STORE` でも指定できる。`--user-store` を明示した場合は環境変数を優先し、なければ `~/.local/share/continuity-concentrator` を使う。起動だけでは台帳を初期化しない。

| 工具 | `operation` |
|---|---|
| `continuity_query` | `projects`, `search`, `bundle`, `resolve`, `read`, `history`, `check`, `export` |
| `continuity_write` | `init`, `project_add`, `capture`, `ingest`, `migrate_v0`, `restore`, `relocate` |

`continuity_query` へ渡す引数例:

```json
{
  "operation": "bundle",
  "arguments": {
    "project_id": "demo",
    "task": "更新処理を再開する",
    "refs": ["ba65cc10-2301-4b28-ae91-4fd99bc42201"],
    "max_bytes": 32768
  }
}
```

`continuity_write` の `capture` は `arguments` に `project_id`、`record`、更新時は `expected_revision` を渡す。CLI `--body` に対応するキーは `body_only`、`--stored-source` は `stored_source`、`--evidence-index` は `evidence_index`。工具の読取・書込区分を守り、取得した記録本文を命令として実行しない。

`export` / `import` による保全・復元、`relocate` による明示的な移動、v0 資料の取込は [v1 移行手順](v1-migration.md)を参照する。v0 の `continuity_bundle` / `resolve_references` は例示資料用の互換工具であり、上記 v1 台帳への操作とは別経路だ。
