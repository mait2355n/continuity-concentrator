# 検証範囲と再現方法

確認するのは、明示したローカル資料から保存・復帰・訂正を一巡できることと、コードの隣の説明を読み、確認した版を台帳へ保存できること。実利用での保守のしやすさ、作業時間や費用の削減は別の評価である。

## 公開経路で確認すること

|利用場面|確認する挙動と失敗|試験入口|
|---|---|---|
|資料の取込|原文・hash保持、範囲外・リンク・非UTF-8・過大資料の拒否|`test_sources_v1`、`test_service_v1`|
|保存と再開|別プロセス再開、不変な旧版、版競合、一括失敗の巻戻し、明示移設|`test_register_v1`、`test_service_v1`|
|未決の相談|同名の案、引用者と発案者、訂正・撤回・採否の対象、末尾未確認、入力衝突、台帳不要のCLI|`test_consultation`|
|必要な理解を選ぶ|同名別UUID、scope、空振り、関係、不足と未確認を保持する|`test_service_v1`、`test_maintenance_v1`|
|古さを見つける|mtimeに依存しないhash照合、依存版の変化、削除、差分の欠落・予算制約|`test_source_changes`、`test_sources_v1`|
|部分訂正|省略欄の保全、観測後の原資料変化と版競合を拒否|`test_maintenance_v1`|
|コード隣接説明|新規作成、七節、著述本文と二原文、無変更同期、古い説明、識別子衝突、対の移動|`test_code_notes`|
|CLI・MCP|同じ結果包、終了値、起動時store固定、読取工具からの書込拒否、再起動後読取|`test_mcp_v1`、`test_public_contract_v1`、`test_code_notes`|
|配布|元checkoutを読まずに実行、資源同梱、sdistからの再構築一致、復元と旧資料移行|`verify_distribution.py`、`test_distribution`、`test_migration_v1`|

既知の不良入力や応答、失敗注入を正常例と組み合わせる。試験が通ることは、まだ試していない故障を排除した証明ではない。

## 再実行

Python 3.11以上とuvを用意し、リポジトリのルートで実行する。

```sh
uv sync --locked --extra test --python 3.13
uv run --locked python -m unittest discover -s tests -v
uv run --locked python scripts/verify_distribution.py --python 3.13
```

配布検証はwheelとsdistを構築し、一時環境へ導入する。別cwdからCLIとMCPを実行する現在の検査には、新しい説明の作成・著述・読取・同期と、既存文書・古いhash・予算の拒否経路も含む。操作数は実際のreportで確認する。元のcheckoutへの読取を拒むため、開発環境に偶然あるファイルで成功することを防ぐ。

検証結果と配布物は既定で `var/distribution-test/` に作られ、公開するソースには含めない。各reportに環境、実行したコマンド、配布物のhash、応答を残す。`--offline` はPython・ビルド・実行依存が取得済みの場合だけ使える。Python 3.11の経路は `--python 3.11` で別に確認する。

`scripts/verify_pilot.py` は、利用者が明示した資料と期待事項を使う評価用の道具である。他プロジェクトや個人の台帳を自動で探索しない。入力、原資料の由来、期待事項、初回の不足、追加読取と残件を保存して用いる。

## 結果を読める範囲

主な検証環境はmacOS、Python 3.11/3.13、同一ホストのローカルUTF-8資料とSQLite。別OS、ネットワーク共有、複数ホスト、電源断時の永続性、大規模運用はこの検査から保証しない。

人間や別モデルが説明を読んで実際に改修を続けやすいか、同内容のMarkdownだけの場合より総負担が減るかは、[コード理解の引継ぎ方針](code-understanding-direction.md)に沿って別に測る。機械検査、Codexへの導入状態、人間の運用受理を同じものとして扱わない。
