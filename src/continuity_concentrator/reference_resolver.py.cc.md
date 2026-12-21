---
schema_version: continuity-code-note/v1
entity_id: fab62c19-34f8-4a08-9614-b84c7b36ff43
source: reference_resolver.py
source_sha256: 635138f03df91ec0532d4a5e7198df92ece061b3cb12da97abf2eb3b8cd51edf
status: inferred
---

# 旧例示資料の識別子を解く

## 役割

[reference_resolver.py](reference_resolver.py) は旧v0のrepo-local例示資料を索引し、識別子から必要欄を小さく取り出す。SQLite台帳の参照解決ではない。表示名を同一性へ使わず、同名・重複識別子・短縮参照の衝突を読み手に残すための読取専用の経路である。

## 構成

`ReferenceRecord` は識別子・資料位置・表示名・状態・本文・handleを持ち、`ReferenceIndex` はidentityとhandleから候補を引く。`build_reference_index` が九つの資料familyを選んで索引する。`_extract_records` はdebtのitemsやdecision_id等の違いを吸収する。`build_short_handle` は資料位置を含めて短縮参照を作る。

`build_reference_resolution_response` が要求schemaと件数を検査し、`_resolve_one` で個々の参照を解く。`_field_value` は仮想欄とドット区切りの本文欄を取り出し、`_project_value` が深さ・配列件数を制限する。`ReferenceSourceError` と `_error_response` が資料読取・索引側の失敗を包む。

## 入出力

`continuity-reference-resolution-request/v0` を受け、complete/partial/unresolvedと、入力順の結果を `continuity-reference-resolution-response/v0` に返す。入力は原識別子、`表示名・識別子`、工具が発行した `@` handle。UUIDは比較用に正規化するが、UUIDでない旧識別子も扱う。

既定の欄はhandle・label・kind・status、深さ0、容器ごとの項目上限10、要求参照上限20。入れ子の物体・配列は型・件数・省略印を返し、深さを指定した場合だけ内容を下げる。source_dirsとhandle_builderの差替え引数は局所検証に使える。

## 守る条件

参照先の循環で位置を解決できない場合も構造化した失敗を返す。非有限の数値を返す場合は JSON に収まる文字列にする。

- 表示名単独からの検索は行わない。表示名付き参照の名前が現行と違っても、識別子が一意ならそれで解き、label_hint_mismatchを警告する。
- 同じ識別子やhandleに複数候補があれば先頭を採らず、ambiguousとして返す。handleと旧識別子の構文が衝突した場合も曖昧さを残す。
- handleは資料profile・source_ref・identityからSHA256とbase32で作る8文字。現行v1台帳の12桁hex handleとは別物で、資料位置の変更でも変わる。
- source familyとschema_versionの一致、通常ファイルとfamily内の位置を確認する。全原資料のschema内容を完全検証する処理と同一視しない。
- 要求参照が上限を超えたら黙って切らず拒む。ok=trueでも個別参照の未解決やmissing_fieldsは残る。ファイル・台帳を変更しない。

## 依存・関連

[paths.py](paths.py.cc.md)のEXAMPLES_DIRとSCHEMAS_DIR、PyYAML、JSON Schemaを使う。[cli.py](cli.py.cc.md)のresolve-refsと[mcp_server.py](mcp_server.py.cc.md)のresolve_referencesから呼ばれる。現行v1は[service.py](service.py.cc.md)のresolveへ進む。旧仕様は[参照解決](../../docs/reference-resolution.md)にある。

## 変更時の確認

重複ID、同じ表示名、名前の訂正、非正規UUID、@で始まる旧id、handle衝突、資料移動、欠落field、深さ0と配列上限を確認する。資料familyを加える場合はid欄・label候補・既定kind・抽出単位を一緒に決める。

## 未確認

例示資料の索引であり、利用者の任意のworkspaceやv1台帳を網羅する機能ではない。解決した識別子の意味の正しさ、外部世界の鮮度、人間の受理は確認しない。
