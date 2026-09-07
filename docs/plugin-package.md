# Codex プラグインの導入

対象は、Continuity Concentrator を Codex から使う利用者と配布担当者。プラグインは技能と MCP 起動設定を束ねる。Python パッケージは別に導入し、Codex が `continuity-concentrator-mcp` を実行できるようにする。プラグインの実在、導入成功、MCP 起動、対象台帳からの読取はそれぞれ確認する。

ここにあるのは導入手順であり、利用者の Codex へ導入済みという状態報告ではない。

## 配布内容

```text
plugins/continuity-concentrator/
  .codex-plugin/plugin.json
  .mcp.json
  skills/continuity-concentrator/SKILL.md
```

manifest の版は `0.1.0`。`skills: ./skills/` と `mcpServers: ./.mcp.json` から同梱物を参照する。技能の正本は `skills/continuity-concentrator/SKILL.md` で、プラグイン内コピーと完全一致させる。Python wheel には CLI/MCP、docs / examples と技能・プラグインの資源コピーが入る。Codexへの導入は上記プラグインディレクトリを明示配置して行う。

公開 v1 工具は読取用 `continuity_query` と書込用 `continuity_write`。応答は `continuity-result/v1`。`continuity_bundle` / `resolve_references` は v0 互換工具として残り、v1 台帳の読取には使わない。

## Python パッケージと保存先

Python 3.11 以上と、配布された wheel を用意する。実際の wheel の絶対パスを指定する。

```sh
uv tool install /absolute/path/to/continuity_concentrator-0.1.0-py3-none-any.whl
command -v continuity-concentrator-mcp
continuity-concentrator-mcp --help
```

プラグインの `.mcp.json` は以下の通り。

```json
{
  "mcpServers": {
    "continuity-concentrator": {
      "command": "continuity-concentrator-mcp",
      "args": ["--user-store"]
    }
  }
}
```

実行には Codex プロセスの `PATH` 上にある `continuity-concentrator-mcp` を使う。開発 checkout の絶対パスや `cwd` に依存しない。端末から実行できても Codex で見つからない場合は、Codex が引き継ぐ `PATH` を確認するか、導入先にある設定コピーの `command` を実行ファイルの絶対パスにする。

`--user-store` は、Codex が引き継ぐ `CONTINUITY_STORE` を優先し、未設定なら `~/.local/share/continuity-concentrator` へ結び付く。既定以外を使う場合は Codex に環境変数を渡すか、導入先の設定コピーを `"args": ["--store", "/absolute/path/to/store"]` にする。CLI の `--store` と同じ保存先を指定する。

保存先への結び付けは初期化を意味しない。対象プロジェクトのルートで、台帳作成とプロジェクト登録を明示して行う。

```sh
export CONTINUITY_STORE="$HOME/.local/share/continuity-concentrator"
continuity-concentrator init
continuity-concentrator project-add --project my-project --root "$PWD"
continuity-concentrator projects
```

別保存先なら最初の行を変更する。root は原資料の読取範囲であり、プラグインの場所や Python パッケージの場所とは別だ。原資料を取り込む手順は [v1 利用手順](v1-usage.md)にある。

## 個人用カタログへ登録する

Codex の `plugin-creator` に付属する補助コマンドを使う。以下は同名プラグインがまだない場合の個人カタログへの初回導入。既存項目がある場合は内容と参照元を確認して後述の更新経路を使い、`--force` で無条件に置換しない。

```sh
cc_plugin_helpers="${CODEX_HOME:-$HOME/.codex}/skills/.system/plugin-creator/scripts"
python3 "$cc_plugin_helpers/create_basic_plugin.py" continuity-concentrator \
  --path "$HOME/plugins" --with-skills --with-mcp --with-marketplace
cp -R /absolute/path/to/continuity-concentrator/plugins/continuity-concentrator/. \
  "$HOME/plugins/continuity-concentrator/"
python3 "$cc_plugin_helpers/validate_plugin.py" "$HOME/plugins/continuity-concentrator"
cc_marketplace=$(python3 "$cc_plugin_helpers/read_marketplace_name.py")
codex plugin add "continuity-concentrator@$cc_marketplace" --json
```

各補助コマンドが失敗したら、その地点で止めて原因を確認する。helperの配置が違う環境では `plugin-creator/SKILL.md` の現用位置に合わせる。既存カタログの別項目や表示順を維持し、新しい一件を追加する。個人用の既定 `~/.agents/plugins/marketplace.json` は自動探索されるため、存在確認に `codex plugin marketplace list` を使ったり、追加のmarketplace登録を行ったりしない。

初回配置はホーム配下 `plugins/continuity-concentrator`、カタログ内のsourceは `./plugins/continuity-concentrator`。カタログ名は固定値を推定せず helper の出力を使う。別のカタログを使う場合だけ、その登録済みルートとsourceを確認する。[OpenAI 公式のプラグイン配置・カタログ仕様](https://developers.openai.com/plugins/build/plugins)

既存の個人プラグインを更新する場合は、参照元のローカルコピーを確認して内容を更新し、既存版の基部を保ったcachebusterを付して再導入する。

```sh
cc_marketplace=$(python3 "$cc_plugin_helpers/read_marketplace_name.py")
python3 "$cc_plugin_helpers/update_plugin_cachebuster.py" "$HOME/plugins/continuity-concentrator"
codex plugin add "continuity-concentrator@$cc_marketplace" --json
```

既存の保存先指定は維持する。marketplace JSONを更新のたびに手編集する方式にはしない。新しい会話で技能と工具を読み込む。

## 読み込みを確かめる

Codex の新しいセッションで、技能と v1 工具の読み込みを確認する。まず書込を伴わない `continuity_query` を使う。

```json
{"operation":"projects","arguments":{}}
```

`ok: true` と登録した `project_id` / root を確認した後、記録済みの対象を検索する。

```json
{
  "operation": "search",
  "arguments": {"project_id": "my-project", "query": "更新競合", "limit": 5}
}
```

期待する記録を返せたことを導入確認の証拠とする。`store_not_configured` なら起動設定、未初期化なら保存先と `init` の実施先、別プロジェクトなら root と `project_id` を調べる。起動エラーに対して別の空台帳を作って済ませない。

MCP を使わず、技能だけを参照して CLI を使うこともできる。checkout の `skills/continuity-concentrator/SKILL.md` を明示して利用するか、導入先の Codex が探索する技能ディレクトリへこの技能フォルダーを配置する。プラグインと技能単体を重複導入する必要はない。

## 検証と更新

checkout では次を確認する。

```sh
cmp skills/continuity-concentrator/SKILL.md \
  plugins/continuity-concentrator/skills/continuity-concentrator/SKILL.md
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
uv run --python 3.13 python scripts/verify_distribution.py --help
```

`cmp` は一致で終了0、差分ありで終了1。試験は正常終了0、失敗時は非0で検証内容を標準エラーへ出す。配布物検証の実行引数は `--help` で確認する。manifest 参照、MCP の実行ファイルと `--user-store`、技能コピーの一致は `tests/test_plugin_package.py` が検証する。これらの成功は利用者の Codex での読込を代替しない。

更新時は Python パッケージとプラグインの版・設定・技能を対応させ、導入済みコピーとカタログ参照先を確認して更新する。設定で独自に指定した保存先を保つ。台帳を保全してから実施し、更新後も `projects` と既知の記録の読取を確かめる。保全・復元は [v1 移行手順](v1-migration.md)を参照する。

プラグインを外す場合は実際のカタログ名を指定する。

```sh
codex plugin remove continuity-concentrator@personal
```

Python パッケージも不要になった場合だけ `uv tool uninstall continuity-concentrator` を実行する。プラグインの削除と台帳の削除は別操作であり、継続記録を消す手順は含めない。
