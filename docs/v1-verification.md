# 検証範囲と再現方法

確認するのは、明示したローカル資料から保存・復帰・訂正を一巡できることと、コードの隣の説明を読み、確認した版を台帳へ保存できること。実利用での保守のしやすさ、作業時間や費用の削減は別の評価である。

## 公開経路で確認すること

|利用場面|確認する挙動と失敗|試験入口|
|---|---|---|
|共通語彙の提示|固定した110語と40例の照合、別の表現、無関連の文、旧版の原文、予算、台帳なしの案内、辞書の破損|`test_guidance`|
|走り書きと原文の引渡し|下書きの独立性、作者未指定、原文の改行、初版の部分読取、誤った工具からの操作拒否|`test_free_notes`|
|参照元の確認|枝の合流、循環、訂正後の版、候補の分離、深さと応答予算の境界|`test_dependents`|
|資料の取込|原文・hash保持、範囲外・リンク・非UTF-8・過大資料の拒否|`test_sources_v1`、`test_service_v1`|
|保存と再開|別プロセス再開、不変な旧版、版競合、一括失敗の巻戻し、明示移設|`test_register_v1`、`test_service_v1`|
|未決の相談|同名の案、引用者と発案者、訂正・撤回・採否の対象、末尾未確認、入力衝突、台帳不要のCLIとMCP|`test_consultation`、`test_public_start`|
|必要な理解を選ぶ|同名別UUID、scope、空振り、関係、不足と未確認を保持する|`test_service_v1`、`test_maintenance_v1`|
|古さを見つける|mtimeに依存しないhash照合、依存版の変化、削除、差分の欠落・予算制約|`test_source_changes`、`test_sources_v1`|
|部分訂正|省略欄の保全、観測後の原資料変化と版競合を拒否|`test_maintenance_v1`|
|コード隣接説明|新規作成、七節、著述本文と二原文、無変更同期、古い説明、識別子衝突、対の移動|`test_code_notes`|
|CLI・MCP|同じ結果包、終了値、起動時store固定、読取工具からの書込拒否、再起動後読取|`test_mcp_v1`、`test_public_contract_v1`、`test_code_notes`|
|配布|元checkoutを読まずに実行、資源同梱、sdistからの再構築一致、復元と旧資料移行|`verify_distribution.py`、`test_distribution`、`test_migration_v1`|

既知の不良入力や応答、失敗注入を正常例と組み合わせる。試験が通ることは、まだ試していない故障を排除した証明ではない。

## 再実行

[開発手順](../CONTRIBUTING.md)で本体が指定した[回帰試験](https://github.com/mait2355n/repository-tests/tree/main/continuity-concentrator)を取得する。上表の試験名は試験側の `continuity-concentrator/tests/`、配布・公開検証用のスクリプトは同じく `continuity-concentrator/scripts/` に対応する。

試験側の `run.py` に `--distribution` を指定すると、wheel と sdist を構築し、別の作業ディレクトリから導入済みの CLI と MCP を実行する。元の開発場所を読まずに相談の再開、原文とその使い道の取出し、説明文の同期、退避・復元、旧資料の移行を確認する。

通常は一時領域を終了時に片付ける。`--save-dist` に新しいディレクトリ名を指定すると、配布物と対応するコミット・ハッシュの記録を保存できる。`--offline` は Python とビルド・実行依存を取得済みの場合に使う。

## 結果を読める範囲

主な検証環境はmacOS、Python 3.11/3.13、同一ホストのローカルUTF-8資料とSQLite。別OS、ネットワーク共有、複数ホスト、電源断時の永続性、大規模運用はこの検査から保証しない。

人間や別モデルが説明を読んで実際に改修を続けやすいか、同内容のMarkdownだけの場合より総負担が減るかは、[コード理解の引継ぎ方針](code-understanding-direction.md)に沿って別に測る。機械検査、Codexへの導入状態、人間の運用受理を同じものとして扱わない。
