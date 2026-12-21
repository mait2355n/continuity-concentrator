---
schema_version: continuity-code-note/v1
entity_id: 8ae2c2fc-3996-4537-8fe0-8651f9dd0c23
source: bundle.py
source_sha256: 3b2ae8c978857f89e45bc4d1590d20757d5a24efe7fcb949a78a82892bbd0190
status: inferred
---

# 旧v0の例示束と目録を選ぶ

## 役割

[bundle.py](bundle.py) は旧v0のMCP continuity_bundleを実装する。repo-localの例示グラフとtask識別子から、bundle・manifest・node・relation・view等への参照を返す。固定した例示資料familyの選定と、明示した場合の暫定生成を行い、現行v1のSQLite台帳の束化とは経路が分かれている。

## 構成

|構成要素|受け持つこと|
|---|---|
|`ArtifactPair` / `PendingArtifactPair`|既存のbundle/manifest対と、検証後に書く未公開の内容を区別|
|`TargetResolution`|要求した対象が実体・path・宣言済み資料・外部端点のどれかを保持|
|`_load_example_index`|family、id、path、宣言された原資料、relation端点、debt状態を索引|
|`_select_existing_artifact_pair` / `_validate_artifact_pair_availability` / `_validate_existing_artifact_constraints` / `_validate_existing_artifact_freshness`|task一致、対の完全性、宣言制約と既存資料の鮮度を検査|
|`_resolve_request_targets` / `_apply_target_resolution`|対象を解き、選定結果へ実際の寄与があるかを確認|
|`_add_node_with_ancestors` / `_add_relation` / `_add_view`|親node・関係端点・viewの参照を展開し、循環や状態条件を扱う|
|`_read_elision_policy` / `_task_relevance`|許可資料とtaskに関係する詳細照会条件を返す|
|`_generate_task_artifacts` / `_write_generated_artifact_pair`|暫定対の内容を作って検証し、既存を上書きせず公開|
|`build_continuity_bundle_response`|要求から選定・応答検証・必要な書込までの順を管理|

## 入出力

`build_continuity_bundle_response(request)` は `continuity-bundle-request/v0` を受ける。taskのidとsummary、許可するsource_scope、target_refs、制約、artifact_modeを使い、`continuity-bundle-response/v0` の参照群とread_elisionを返す。bundleとmanifestのfamilyは要求範囲に必要。

既定existing_onlyでは一致する既存対が要る。generate_missingは対が無い場合に限り、PROJECT_ROOT配下のvar/generated/continuityへslug付きのbundle/manifestを新規作成する。生成内容と応答のschema検査が通ってから書込へ進む。対応する資料を持たない対象を、解決しただけで選定成功にはしない。

## 守る条件

例示資料のルートと選択した種類のディレクトリがシンボリックリンクなら、列挙の前に範囲外として拒む。

- task.idが同じでもsummaryが違う対、複数の候補対、片方だけある対を黙って選ばない。既存の不完全な対を生成で修復したことにしない。
- 対象は厳密なid、安全なrepo内path、選択bundleの原資料宣言、宣言されたrelation端点から解く。未知対象を名前の類似から補わない。
- 状態・source_scope・件数制約を保ち、対象がnode/ref/detail等の返却に寄与した証拠を要求する。nodeの親循環はgraph_cycle_detectedで拒む。
- 既存対の鮮度はgenerated_atと許可された依存資料のmtimeを比較する。明示した歴史snapshotの例外がある。現行v1の保存hash照合と同一の方式ではない。
- generate_missingは既存出力を上書きしない。二つを一時領域に作ってhard linkで公開し、第二の公開に失敗した場合は先に公開した一方を取り除く。全ての観測者に二ファイルが同時出現する保証とは異なる。
- read_elisionは詳細照会の判断材料。docsが許可されなければnot_supported、taskに関係する衝突・負債等があればpartialとなる。生成物はprovisionalであり人間受理ではない。

## 依存・関連

[paths.py](paths.py.cc.md)の例示資料とschema、PyYAML、JSON Schemaに依存し、[mcp_server.py](mcp_server.py.cc.md)の旧continuity_bundleから呼ばれる。現行台帳の束化は[service.py](service.py.cc.md)にある。[旧MCP契約](../../docs/mcp-continuity-bundle-contract.md)と[生成物の扱い](../../docs/generated-artifact-lifecycle.md)が、この互換経路の条件を記す。

## 変更時の確認

task一致・曖昧/不完全な対・範囲外対象・親循環・制約で落ちる端点・選定に寄与しない対象を確認する。生成を変えるときはschema不正のまま書かないこと、既存pathやsymlinkの拒否、二番目の公開失敗時の回収を調べる。旧鮮度印を現用資料へ書換えた証明として再利用しない。

## 未確認

例示資料に沿った決定的選定であり、任意案件の意味検索や必要情報の完全性を保証しない。旧mtime方式の現在判定は外部権威の検証ではない。資料本文の十分性と人間の運用受理は未確認。
