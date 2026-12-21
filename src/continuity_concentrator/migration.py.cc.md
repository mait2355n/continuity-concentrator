---
schema_version: continuity-code-note/v1
entity_id: d54448f5-211f-4aab-8eec-f2392aed7707
source: migration.py
source_sha256: a22497f07d287b989b59ef0e01899d11c8ea923083197825d7031e42dec14b08
status: inferred
---

# v0資料を根拠付きのv1記録へ移す

## 役割

[migration.py](migration.py) は、明示的に選んだ旧v0文書をv1台帳へ投影する。旧原文、識別子、状態、参照の不確かさを残し、移行しただけで意味や人間の審査が新しく確認されたことにしない。既に人手で訂正された移行済み記録を、再取込で消さないことも受け持つ。

## 構成

`SCHEMAS` はfragment/node/folio/debt/activation-decision/relation/atlas/viewの八形式を定義する。`_UniqueLoader` と `_load` が重複キー・不正schema・JSONへ無損失で表せない入力を拒む。`_surface` が形式ごとの復帰面、`_status` が状態対応を作る。`_marker` と `_digest` は旧出自と投影後の著者変更を識別する。`migrate_v0` が全入力を準備し、二段階で記録・明示関係を組み立てて最後に一括保存する。

## 入出力

`migrate_v0(register, project_id, patterns, scope=..., dry_run=False)` に対象patternと非空のfallback scopeを渡す。debtはitemsごと、それ以外は文書ごとに記録化する。既存UUIDは保持し、UUIDでない旧idはstore_idをnamespaceとし、projectと旧idからUUID5を作る。

bodyには旧container全文とmigration marker、evidenceには原資料と読めた根拠snapshotを保持する。結果は旧idから新UUIDへのmapping、create/update/unchanged件数、除外・未解決を返す。dry_runでも探索・読取・検査・投影を行うが台帳へは保存しない。

## 守る条件

明示された `file` の根拠は、拡張子のないファイルも保存する。命令や URL として明示した参照は、資料への案内に残すだけでファイルとして開かない。

- 同じ旧id又は衝突する新UUIDを複数入力で定義したら拒む。既存UUIDのproject・origin・markerが違う場合も上書きしない。
- 旧投影のdigestと保存記録が違えばmigration_record_modifiedで停止する。再実行で必要なrelation資料を落とした場合も拒む。
- parentやrelated等の参照は、解決できても依存の意味を推定しない。confirmedでv1の四種類へ表せる明示relationだけを辺にし、改版はnullの未確認状態を残す。
- 同内容の根拠は旧観測時刻を再利用し、同じ投影の再実行で版を増やさない。元資料から消えた旧idも保存改版は消さず未解決へ出す。
- 全記録を準備・正規化した後、put_manyで一括保存する。根拠読取失敗を無根拠の成功へ変えない。

## 依存・関連

[sources.py](sources.py.cc.md)の探索・安定読取、[records.py](records.py.cc.md)の正規化、[register.py](register.py.cc.md)の比較更新を使う。schema位置は[paths.py](paths.py.cc.md)。移行の公開入口は[service.py](service.py.cc.md)、使用条件は[v1移行手順](../../docs/v1-migration.md)にある。

## 変更時の確認

八形式の投影、debtの複数items、旧UUIDと文字列id、unsupported関係、未解決参照、同内容再実行、手書き改訂後の拒否、一括途中失敗を確認する。schemaの変更は受理する旧資料を変えるため、実装ファイルのhashだけを見て影響なしにしない。

## 未確認

移行先で意味・根拠鮮度・人間審査を再確立する処理ではない。旧scopeが構造化物体だった場合はbodyに残してfallbackを使うため、その案件で望ましいscopeへの対応付けは別途判断を要する。
