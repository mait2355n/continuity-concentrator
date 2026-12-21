---
schema_version: continuity-code-note/v1
entity_id: 29c0b37a-600b-493e-b5b3-24057dbc2345
source: service.py
source_sha256: f944586c1db561a7e66c945a1db3408e88befa3b5dbe2d72636984ad714b5d61
status: inferred
---

# 台帳・原資料・復帰の操作を繋ぐ

## 役割

[service.py](service.py) は現行v1の共通操作層。明示storeとprojectを保ち、台帳への保存、原資料観測、字句検索、関係の展開、復帰用の束を組み立てる。コードの隣の説明を作成・読取・同期する入口も持つ。CLIとMCPで挙動を分岐させず、この層を共有する。旧v0の例示束化は別のbundle.pyにある。

## 構成

|構成要素|受け持つこと|
|---|---|
|`ContinuityService` / `_live_root`|Registerの保持と、登録rootの消失・別位置への変更の検査|
|`capture` / `update` / `ingest`|全記録の著述保存、疎な訂正、原文の自動取込の責任を分離|
|`code_note_init` / `code_note_read` / `code_note_sync`|code_notesの対応関数へ渡し、隣接文書の新規作成、鮮度付き読取、観測値に基づく台帳同期を公開|
|`scope_matches` / `_terms` / `_score` / `search`|scope候補と字句得点、安定順位、surface/index表示|
|`bundle`|明示ref・必須記録・字句候補から、後継・依存・衝突・負債を展開して予算内の束を作る|
|`resolve` / `read` / `_stored_excerpt` / `history`|指定欄、保存改版、現行根拠の抜粋を分けて読む|
|`source_changes` / `check`|保存差分と、DB整合性・根拠鮮度の報告|
|`export` / `restore` / `relocate` / `migrate_v0`|復旧・明示移設・旧資料からの移行の取次ぎ|
|`invoke` / `envelope` / `_measure_budget`|公開操作集合・署名・例外包と、成功応答全体の正規JSON計量|

## 入出力

`guide` は台帳に触れる前に[文脈からの選択](guidance.py.cc.md)へ渡す。`bundle` の `guide` が真なら、通常の選択が終わってから参考欄を加え、応答全体の予算を再計量する。不足時に記録を減らして再選択しない。

`note` は原文と任意の作者・見出し・範囲を受け取り、毎回新しい下書きを作る。`dependents` は起点の識別子を確かめ、一案件の最新版一覧を[参照元の検索](dependents.py.cc.md)へ渡す。通常の `bundle` の選択は拡げない。

原資料の読取では、識別子、版番号、外側の JSON を合わせた実際の長さを上限から引く。最初の一行も入らなければ、応答全体に必要なバイト数を返す。`refresh_evidence` 付きの `update` は保存直前に対象ルートと全観測値を再確認する。確認後のファイル変更までは防げない。

公開入口は `invoke(store, operation, arguments)`。`continuity-result/v1` のok・operation・data・errorを返し、操作名のhyphenをunderscoreへ揃える。未知操作や署名に合わない引数を拒む。`ContinuityService` の各メソッド自体はdataを返すため、公開応答全体の予算を要する利用はinvokeを通す。

captureはpathだけの根拠をsnapshotにし、指定がないrelation改版をその時点の対象へ結び付けて一括保存する。updateは期待改版を必須とし、省略した著者欄を保持する。ingestは明示patternから原文と冒頭の文字通りの抜粋をdraftにする。自動の意味抽出ではない。

searchは照合結果・総候補件数・省略件数を返す。bundleは各記録の浅いsurface、契約、不確実性、根拠metadata、関係とmanifestを返し、長いbody・保存原文は詳細読取へ分ける。readは既定で保存記録全体、body_onlyで保存本文、evidence_indexで現行原資料、stored_source併用で保存根拠を返す。

code_note三操作はproject_idとroot相対のコードpathを受ける。initはFILE.cc.mdのdraftだけを新規作成する。readは冒頭metadataを除くMarkdown全文と七節、コード・文書の観測hash、source_state・register_state・record_revisionを返す。syncは期待改版と両hashを受け、本文と二つの原文をnote記録へ保存する。文書が編集元で、同期はコードや文書へ書き戻さない。

## 守る条件

置換の途中にある `superseded` の記録も、後継を探すときは辿る。末端が廃止済みならその状態を明示する。置換の対象が参照した版からさらに訂正され、廃止扱いでない場合は両者を残し、`supersession_revision_changed` を衝突欄に示す。循環のある経路は他の根から使い回さない。

- `read`、`history`、`resolve`、`bundle`、`source_changes` は、表示名が「@」で始まっても末尾の「・UUID」で記録を読む。短縮名だけを渡すと同じ台帳内の別記録を指す場合がある。
- `_read_ref` の変換は照会に限る。更新や移転には案件、UUID、改訂番号を照合して使う。関係先の版を自動取得する処理も従来のまま。
- updateは取得時と保存時に期待改版を確認する。根拠刷新にはpatch後の全pathに一致する観測hash表を要求し、現行が違えば保存前にsource_changedで拒む。表を渡しただけで文面を確認済みにしない。
- `record_surface` だけ子欄を併合し、他の配列・物体は指定された全体を置換する。captureの全置換と取り違えない。ingestは著者が変更した本文・surfaceを自動で上書きしない。
- scopeが空なら全記録、指定時は空scope・同一・スラッシュ成分単位の祖先と子孫を候補にする。字句得点はlabel=8、tags=6、surface/契約=4、body=1。同点はUUID順で、index表示に変えても順位は変わらない。
- bundleの明示refsとscope内のrequired、選択されたopen・未解決debt・衝突両端を落とさない。必須性を宣言された依存等へ伝播する。candidate_refは依存へ昇格しない。
- 後継分岐や循環、不在参照、未固定・変更された依存改版、根拠の不一致を開示する。任意本文を省いてもmanifestの未解決・失効候補等を消さない。
- 公開成功包の予算は正規JSONのUTF-8 bytes。既定32768、範囲512〜4MiB。必須内容が入らなければbudget_too_small。CLIの改行とMCP外枠は計量外。
- code_note_readも成功包全体を予算計量し、説明を切り詰めて成功にしない。source_stateがchangedでも読取を認め、同期は文書に記した確認hashの古さ、観測後の変化、改版・同一性の競合を別々に拒む。syncの期待改版0は新規を意味する。
- code_note_initは登録root内へ文書を作る例外的なファイル書込だが、既存文書の上書き、コードの変更、台帳登録は行わない。雛形の生成を意味の抽出として扱わない。
- hashのcurrent、著者のconfirmed、read_elisionのsupported、人間受理を同一視しない。原資料編集や仕様・判断変更前には詳細の確認を要する。

## 依存・関連

保存は[register.py](register.py.cc.md)、形の検証は[records.py](records.py.cc.md)、原資料観測は[sources.py](sources.py.cc.md)、差分は[source_changes.py](source_changes.py.cc.md)、移行は[migration.py](migration.py.cc.md)。入口は[v1_cli.py](v1_cli.py.cc.md)と[mcp_server.py](mcp_server.py.cc.md)。全体の契約は[公開契約](../../docs/v1-contract.md)、意味継承の狙いは[コード理解方針](../../docs/code-understanding-direction.md)にある。

隣接説明の検証・対応付け・同期の取引は[code_notes.py](code_notes.py)へ集約する。編集元と台帳の関係、移動、観測値の扱いは[コードの隣に理解を置く](../../docs/code-notes.md)を参照する。

## 変更時の確認

一つの操作を変えたら、invoke・CLI・MCPが同じdataと失敗を返すか確認する。検索を変える場合はbundleのscope、必須候補、順位・予算への波及を見る。保存を変える場合は観測後の原資料変更、版競合、省略欄、旧版保持を確認する。root消失時も保存済みの復帰情報を読める経路と、現行原資料を要求する経路を分ける。

隣接説明の入口を変える時は、initの既存文書拒否、変更コードの読取開示、同期の期待値拒否、同内容の再同期で改版しないことを確かめる。code_note_readメソッド単体は予算引数を委譲先へ渡さないため、公開予算の確認はinvokeを経由する。

## 未確認

字句検索は意味の網羅検索ではない。未登録依存と外部世界の変更は観測できず、束に不足がないことも自動証明しない。本文は構成と宣言契約からの説明であり、全利用場面の改修容易性と人間受理は未確認。
