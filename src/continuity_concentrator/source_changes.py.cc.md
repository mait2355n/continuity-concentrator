---
schema_version: continuity-code-note/v1
entity_id: 6c1c450a-d2c4-4330-af09-ec8c2c4bc4c8
source: source_changes.py
source_sha256: 7401e279c2536bf31e45bb77459f8e3059fb601ebdecbbeb0d41dd7e4f08d9a7
status: inferred
---

# 保存根拠から現行原資料への差分

## 役割

[source_changes.py](source_changes.py) は、明示した記録が持つ保存原文と現行原資料を比較する。同じ根拠を何度も読んで返す負担を減らしつつ、どの記録のどの根拠に対応する差分かを失わないため、pathと保存hashを組にして扱う。意味への影響判定や記録の訂正は行わない。

## 構成

`compare_sources` が主入口。記録のsnapshotを再検査し、`(path, 保存hash)` の群と所有者を作る。現行ファイルはpathごとに一度だけ `snapshot_source` で観測し、各保存版と照合する。`_lf_lines` はLFだけで分割してCRを保ち、`_unified_diff` がunified形式の差分と末尾未改行の印を作る。群の上限は `MAX_COMPARISON_SOURCES=200`。

## 入出力

`compare_sources(root, records, paths=None, context_lines=3)` は、正規化済み記録の配列を受ける。返却はrecords、sources、missing_paths。sourcesのownersは `表示名・UUID` と零始まりevidence_indexで、source_idのe1等はpath/hash順の応答内識別子になる。現行に差がある場合だけdiffを付け、欠落や読取不能も状態と理由で返す。全体の成功包・不在ref・予算はservice側が加える。

## 守る条件

- `paths=None` は選択記録の全根拠、`paths=[]` は観測なし。指定したが登録にない位置はmissing_pathsへ残す。
- 同じpathでも保存hashが違えば別群。同じbytesでもpathが違えば別群。各記録の未観測根拠数を保持する。
- 保存snapshotのhash・sizeを再検証し、破損した基線を正常な差分として使わない。context_linesはboolを除く0〜10の整数。
- diffの途中省略は行わない。完全な応答を収める責任は呼出側にあり、返却した差分も適用可能なパッチの保証ではない。
- currentはbytes一致であり、説明の正しさ・未登録依存の不存在・訂正済みの証明ではない。

## 依存・関連

[sources.py](sources.py.cc.md)のroot・path検査と安定読取、[records.py](records.py.cc.md)のsnapshot検証を使う。公開操作は[service.py](service.py.cc.md)のsource_changes。[選択と訂正の手順](../../docs/code-maintenance.md)が、差分を読んだ後に意味を判断してupdateする流れを示す。

## 変更時の確認

同位置の異版、異位置の同内容、重複した所有根拠、登録にないpath、paths空配列、CRだけの変更、末尾未改行、欠落・読取不能を比較する。群の並びや所有者を変える場合、source_idを永続参照として誤利用させない。

## 未確認

登録されていないファイルや依存先を発見する機能はない。複数の現行ファイルは別々に観測する。意味訂正の要否と人間による差分読解の成否は別途確認が要る。
