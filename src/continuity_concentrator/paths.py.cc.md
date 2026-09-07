---
schema_version: continuity-code-note/v1
entity_id: f3939468-5bb5-4589-91ec-0c0de6a8294b
source: paths.py
source_sha256: f4ad74e7cb99d07113873a27770b1988bf49d92d4e5035695bec7d6cf5ef7103
status: inferred
---

# 同梱資料の位置を決める

## 役割

[paths.py](paths.py) は、ソース作業場と通常導入されたwheelで、同じ規約・例示資料を見つける。作業中のディレクトリに依存せず、パッケージ自身の位置から資料の根を選ぶ。利用者のproject rootやSQLiteの保存先を決める処理ではない。

## 構成

`resource_root()` が `__file__` の実位置からパッケージの親を調べる。親の名前がsrcで、上位にpyproject.tomlとdocs/schemasがあればその作業場を返し、そうでなければパッケージ内の `_assets` を返す。`PROJECT_ROOT`、`EXAMPLES_DIR`、`SCHEMAS_DIR` はこの結果からimport時に設定する。`schema_path(name)` は単一のschemaファイル名を受ける補助関数。

## 入出力

`resource_root()` は引数なしでPathを返す。`schema_path("continuity-record-v1.schema.json")` は同梱schemaのPathを返し、内容を読み込んだり存在を保証したりはしない。ファイルの作成・変更はない。

## 守る条件

- `schema_path` は空名、ディレクトリを含む名、backslash、`.schema.json` 以外の末尾をValueErrorで拒む。
- `PROJECT_ROOT` は同梱資料の根であり、現行v1の利用者の原資料rootや台帳へ流用しない。
- `_assets` を選べたことと、必要な資料が包装されていることは別に確認する。

## 依存・関連

標準ライブラリのpathlibを使う。[migration.py](migration.py.cc.md)はここから旧schemaを読み、[bundle.py](bundle.py.cc.md)と[reference_resolver.py](reference_resolver.py.cc.md)は旧例示資料を辿る。[包装設定](../../pyproject.toml)のforce-includeが `_assets` の内容を決める。

## 変更時の確認

作業場内・別の作業ディレクトリ・wheel導入先から同じschemaと例示資料を解決できるかを確認する。配置判定を変える場合、資料が欠けた作業場を導入済みパッケージとして誤認しないかも見る。

## 未確認

zipimport等の通常と異なる導入形態は、このPathによる実装だけでは対応を主張できない。各配布物への資料同梱と、人間による本文の受理は別途確認を要する。
