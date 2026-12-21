---
schema_version: continuity-code-note/v1
entity_id: 7f4243f5-c2a0-42fd-8bec-cd2101f7cd35
source: register.py
source_sha256: ad4eb1d14be28cefeb347d30090aa2c543d1689232cde62914d88814c4811d00
status: inferred
---

# SQLite台帳と不変の改版履歴

## 役割

[register.py](register.py) は明示された保存先の `register.sqlite3` に、projectの束縛と記録の全改版を保存する。検索語からの候補選定や原資料の意味解釈は受け持たない。更新を既存行の上書きにせず、期待した最新版への追記にすることで、競合時の取り違えと復旧時の履歴喪失を避ける。

## 構成

|構成要素|受け持つこと|
|---|---|
|`Register` / `_connection`|明示store、既存DB接続、版検査、読取取引と書込取引、失敗時の巻戻し|
|`initialize` / `add_project`|DB表・不変履歴triggerの初期化とproject root登録|
|`put` / `put_many`|正規化、期待改版の照合、同内容の無操作、全件一取引の追記|
|`get` / `list_records` / `history`|最新版又は指定版・全履歴の取得|
|`_make_handle` / `_resolve` / `handle`|store UUIDとentity UUIDから短縮参照を作り、衝突を拒む|
|`relocate_project`|期待rootを条件に束縛だけを移し、移設履歴を追加|
|`export_data` / `_validate_backup` / `import_data` / `check_integrity`|全履歴の保存・復元契約とDB整合性の検査|

## 入出力

`Register(store)` の構築だけではDBを作らない。初期化後、`put(payload, project_id=..., expected_revision=...)` が保存metadata込みの記録を返す。`put_many` はUUIDごとの期待改版表を受け、一件でも不正なら全件を戻す。新規は期待改版を指定せず、既存は正確な最新版を要求する。

exportはstore_id、projects、project_history、全records改版を持つ `continuity-register-backup/v1` のdictを返す。出力ファイルは呼出側が保存する。importは初期化済みの空台帳だけに入り、backupのstore_idも復元する。原資料のファイル内容を移動・書換する操作はない。

## 守る条件

根拠の更新時は、呼び出し側が指定した観測条件を SQLite の確定直前にも検査する。同内容の保存も対象に含み、検査で例外が出ればその取引を取り消す。作業場所の移設時は時計が戻っても、登録時刻や直前の移設時刻より前の時刻を履歴に書かない。

- 改版一致を同内容判定より先に確認する。本文が同じでも古い期待改版による更新は拒む。
- 同じUUIDは一つのprojectに属する。labelやpath、同一bytesを理由に別UUIDを自動結合しない。
- recordsとproject_historyの既存行はUPDATE/DELETE triggerで保護する。新改版はcreated_atを保ち、updated_atを後退させない。
- 最新のkind=source記録は同じproject内で同じorigin pathを共有できない。この制約だけで全kindの出自重複を検出すると考えない。
- restoreは改版の1始まりの連続性、projectとcreated_atの維持、時刻・root移設履歴・snapshot整合性を先に検査し、既存台帳へ混ぜない。

## 依存・関連

[records.py](records.py.cc.md)の正規化・共通例外・JSON表現と標準SQLiteを使う。原資料観測と操作順の組立ては[service.py](service.py.cc.md)。移行は[migration.py](migration.py.cc.md)が同じ一括保存を使う。[公開契約](../../docs/v1-contract.md)に台帳とbackupの形がある。

[code_notes.py](code_notes.py)の同期は `_connection`・`_project`・`_insert_record` を使い、同一取引の中で文書固有の同一性・位置・期待改版・観測値を検査する。noteの位置競合はその上位処理が担当し、Registerのkind=source位置制約とは別に保つ。

## 変更時の確認

新規・同内容再実行・古い期待版・異projectのUUID・一括の途中失敗を対にして確認する。表やbackupを変えるときは古い全改版の読取と空台帳への復元を含める。短縮参照を変えるならrestore後も同じ参照が解ける条件、移設を変えるなら原資料の移動とroot束縛の変更の区別を確認する。

内部の取引・挿入補助を変える場合は、code-note-syncの版競合と同内容無操作も影響先として確認する。

## 未確認

SQLiteの検査成功は、保存説明の意味や、参照先が全て実在することの証明ではない。OS・ディスク故障全般に対する耐久性、人間による復旧運用の受理はこの説明では立証していない。
