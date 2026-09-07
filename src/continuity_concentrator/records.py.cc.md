---
schema_version: continuity-code-note/v1
entity_id: 38d6205f-ae26-426b-9383-c71f06fcfb60
source: records.py
source_sha256: ec759bfb1e838ebdadd04b086119963f7595b348c1f4200553adf82281f18640
status: inferred
---

# 著述記録の形と同一性を揃える

## 役割

[records.py](records.py) は、著者が渡した記録を `continuity-record/v1` の形へ正規化する。ここで確認するのは欄・型・上限・UUID・保存根拠のバイト整合性。原資料の現行状態を読んだり、記述の真偽を決めたりはしない。保存前の検査を台帳と利用経路で共有するための層である。

## 構成

|構成要素|受け持つこと|
|---|---|
|`ContinuityError`|code・message・detail・hintを持つ共通の業務例外|
|`canonical_json` / `json_bytes`|Unicodeをそのまま残し、キー順・区切りを固定し、NaNを拒むJSONとUTF-8サイズ|
|`identity`|UUID又は `表示名・UUID` を正規UUIDへ変換。表示名単独を拒む|
|`_object` / `_text` / `_array` 等|許可欄、文字列・配列上限、改版・時刻・project名を検査|
|`_snapshot`|保存原文からSHA256とbyte数を再計算し、根拠snapshotを正規化|
|`normalize_record`|著者欄を揃え、既定値を補い、台帳管理のmetadataを返却coreから除く|

## 入出力

`normalize_record(payload, project_id)` はdictを受け、保存用の新しいdictを返す。label・kind・record_surfaceは必須。surfaceにはcontext/current_state/actionの非空文字列とdetail_refs配列が要る。新規entity_idの省略時だけUUID4を作る。statusはdraft、requiredはfalse、本文や配列は空が既定。入力中のrevision・created_at・updated_atは妥当性を確認するが、その値を返却coreへ採用しない。時刻は `utc_now()` がUTCの文字列を返す。

## 守る条件

- `entity_id` 欄はUUIDだけ。`表示名・UUID` は参照の表記であり、名前の一致で記録を結合しない。
- 許可外欄や不正な型を拒み、boolを改版番号として受理しない。本文と根拠原文はそれぞれUTF-8で1MiB以内。
- 根拠はpath・sha256・size_bytes・observed_at・textが揃ったsnapshotであること。hashとsizeをtextから検査し、現行ファイルの観測とは区別する。
- relationは宣言された型・参照・正のrevision又はnullを保持する。nullから最新版を推測しない。
- status=confirmedも著者の宣言であって、正規化による意味の認証や人間受理ではない。

## 依存・関連

外部I/Oを持たない標準ライブラリの処理。[register.py](register.py.cc.md)がこのcoreへ改版・時刻を加えて保存し、[service.py](service.py.cc.md)がpathだけの入力から根拠を取得する。[sources.py](sources.py.cc.md)は現行bytesを観測する。欄の定義は[公開契約](../../docs/v1-contract.md)を参照する。

## 変更時の確認

欄や正規化を変えたら、新規保存・一括保存・古い改版のexport/restore・部分更新を一緒に確認する。JSONの表現を変えれば、同内容判定、hash材料、公開応答予算へ波及する。snapshotの改行や非ASCIIを勝手に正規化しない。

## 未確認

妥当な形の記録にも誤記や未知の依存は残り得る。正規化済みという事実から意味の網羅性、原資料の鮮度、人間の最終受理は判断できない。
