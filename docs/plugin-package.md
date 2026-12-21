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

manifest の版は `0.3.0`。`skills: ./skills/` と `mcpServers: ./.mcp.json` から同梱物を参照する。技能の正本は `skills/continuity-concentrator/SKILL.md` で、プラグイン内コピーと完全一致させる。Python wheel には CLI/MCP、docs / examples と技能・プラグインの資源コピーが入る。Codexへの導入は上記プラグインディレクトリを明示配置して行う。

公開 v1 工具は読取用 `continuity_query` と書込用 `continuity_write`。応答は `continuity-result/v1`。`continuity_bundle` / `resolve_references` は v0 互換工具として残り、v1 台帳の読取には使わない。

## Python パッケージと保存先

Python 3.11 以上と、配布された wheel を用意する。実際の wheel の絶対パスを指定する。

```sh
uv tool install /absolute/path/to/continuity_concentrator-0.3.0-py3-none-any.whl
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

プラグインの配布元は本体の `plugins/continuity-concentrator/`。このディレクトリをカタログに登録してある場合は、カタログの名前と参照先を確かめる。以下はカタログ名が `personal` の例。

```sh
codex plugin add continuity-concentrator@personal --json
```

登録がまだなら、[プラグイン配置とカタログの仕様](https://developers.openai.com/plugins/build/plugins) に沿って、上記ディレクトリを参照する項目を追加する。個人のカタログで `./plugins/continuity-concentrator` を参照する構成なら、参照元に `.codex-plugin`、`.mcp.json`、`skills` も含めて配置する。既存の項目や別のプラグインを上書きしない。

更新時はカタログの参照先にあるプラグインを新しい版で更新し、同じカタログから再導入する。保存先の設定を引き継ぎ、新しい会話で技能と工具を読み込む。CLI と MCP の両方で `--version` を確認する。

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
```

`cmp` は一致で終了0、差分ありで終了1。manifest の参照、MCP の実行ファイルと `--user-store`、技能コピーの一致は[外部の回帰試験](../CONTRIBUTING.md)でも確認する。

更新時は Python パッケージとプラグインの版・設定・技能を対応させ、導入済みコピーとカタログ参照先を確認して更新する。設定で独自に指定した保存先を保つ。台帳を保全してから実施し、更新後も `projects` と既知の記録の読取を確かめる。保全・復元は [v1 移行手順](v1-migration.md)を参照する。

プラグインを外す場合は実際のカタログ名を指定する。

```sh
codex plugin remove continuity-concentrator@personal
```

Python パッケージも不要になった場合だけ `uv tool uninstall continuity-concentrator` を実行する。プラグインの削除と台帳の削除は別操作であり、継続記録を消す手順は含めない。
