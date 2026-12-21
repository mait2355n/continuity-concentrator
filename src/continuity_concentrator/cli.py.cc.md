---
schema_version: continuity-code-note/v1
entity_id: 51bb7fd6-5d55-48d2-ba64-9279b103e1eb
source: cli.py
source_sha256: f35ba0a83fb1060745b0d15d888ee09e6451527ba9b10c30123c95c43c11c6bf
status: inferred
---

# コマンド入口と旧Atlas/Folio生成

## 役割

[cli.py](cli.py) は `continuity-concentrator` のトップレベル入口。v1操作はv1_cliへ渡し、旧v0のnames・create-folios・resolve-refsをここで残す。旧生成の書込や終了値を、現行台帳操作の契約へ混ぜないため、この分岐を辿る。

## 構成

`build_parser` がv1 parserを登録してから旧三コマンドを追加する。`main(argv)` は解析後にv1を先に委譲する。`NAMING_CONTRACT` はAtlas/Folioの名称定義。`create_folios_from_batch` は入力と生成物を検証してファイルを書き、`build_atlas_and_folios` は既存batchから図譜と継続箋のdictを作る。`load_yaml_mapping`、`validate_mapping`、`write_yaml`、`display_ref` が旧生成を補助する。

## 入出力

`--version` でパッケージ版を返す。`demo` で同梱の相談例を試せる。`create-folios` は出力名の重複を事前に拒み、出力先の途中のリンクや他のファイルと実体を共有する上書き先を避ける。

namesは名称JSONを標準出力へ返す。create-foliosはbatch YAMLとoutput-dirを受け、atlas.yamlとfolios配下の各 `.folio.yaml` を作り、書いたpathの一覧を返す。resolve-refsは旧識別子・表示名付き参照・短縮参照から、選択した欄・深さ・件数のv0結果を返す。

旧参照解決は操作成功でも未解決を含めば終了値3、全件解決なら0。処理失敗は1、argparseの誤用は2。旧経路の失敗JSONは標準エラーへ出る。v1はv1_cli.runの出力・終了値へ従う。

## 守る条件

- 旧生成はbatchとatlas/folioのschemaを先に検証し、既存出力があれば `--force` なしでは上書きしない。
- 旧生成の各ファイルは順次書く。途中障害まで含む複数ファイルの原子性を、この実装へ付け足して説明しない。
- 生成folioのreview_statusはprovisional。指定されたsurfaceやattachmentsの投影であり、自動意味抽出や受理ではない。
- 旧resolve-refsの終了値3を、v1操作の失敗や検索結果の空と取り違えない。

## 依存・関連

現行コマンドは[v1_cli.py](v1_cli.py.cc.md)、旧参照解決は[reference_resolver.py](reference_resolver.py.cc.md)。schemaは[paths.py](paths.py.cc.md)が選ぶ資料根を使う。旧一括生成の契約は[Atlas/Folioの一括生成](../../docs/bulk-documentation.md)、現行の入口は[v1利用手順](../../docs/v1-usage.md)を参照する。

## 変更時の確認

新コマンド名が旧名と衝突しないか、v1分岐へ届くか、旧三コマンドの出力先・終了値を維持するかを確認する。folio生成を変えるなら、同名ファイル・force・batch不正・複数対象と、原資料を変更しないことを見る。

## 未確認

既存batchからの構造投影は、生成された説明が作業に十分であることを証明しない。旧出力の障害時回復と人間による文章の使いやすさは、この本文からの保証範囲外。
