# v0記録の移行と復元

v0の例示資料は過去の状態を含む。v1へ移したことを、現在の検証済み状態や導入認可へ読み替えない。互換CLI `names` / `create-folios` / `resolve-refs` と互換MCPは残るが、v1 Registerとは別の例示資料経路だ。

## 明示移行

登録済みprojectのルートから相対パスを指定する。資料の取込範囲を先にdry-runで確認できる。各コマンドには `--store` 又は環境変数 `CONTINUITY_STORE` が必要。

```sh
continuity-concentrator migrate-v0 --store /absolute/store --project legacy \
  --scope legacy-review --include 'examples/fragments/*.yaml' \
  --include 'examples/nodes/*.yaml' --include 'examples/relations/*.yaml' --dry-run
```

同じ入力から `--dry-run` を外すと一括保存する。MCP `continuity_write` の operation は `migrate_v0`、arguments は `project_id`、`patterns`、空でない `scope`、任意の `dry_run`。返却は共通 `continuity-result/v1` 包、dataに files、excluded、mapping、record_count、created、updated、unchanged、unresolved を持つ。入力規格違反や曖昧な識別子は一件でも全体拒否し、部分保存しない。

対応するv0規格は fragment、node、folio、debt、activation-decision-record、relation、atlas、view。元の規格で検証し、記録固有IDを持たないbundle/manifestなどは `migration_schema_unsupported` で拒否する。束のtask IDを文書自身のIDに流用しない。

- UUIDである旧IDは維持する。その他はstore UUIDを名前空間、project IDと旧IDを材料にUUID5へ写し、mappingへ旧ID・新UUID・由来を残す。同じ旧IDが複数定義された時は曖昧なまま統合しない。
- debt集合は項目ごとの記録になる。node/folio等の浅い記録面を保ち、atlas/viewと関係記録は原文を保つnoteとして扱う。元YAML全文をbodyと根拠snapshotに保持する。
- 元のconfirmed等の宣言は保存するが、全件に歴史的根拠の未再検証をuncertaintyとして付す。pendingの導入判断を許可済みへ変えない。
- v1と同義で、confirmedかつ両端が特定できる関係だけを写す。related、contains、produces、stale_propagates_to等をdepends_onへ推測変換しない。未変換や未解決はunresolvedと各記録のuncertaintyへ残す。依存revisionは未確認なので、採用前に根拠と対象を確認して `capture --refresh-relations` で明示更新する。
- 再実行で入力が変わらなければ旧snapshotとrevisionを維持する。元資料の変更は新revisionとなる。移行後に人為訂正された記録はprojection hashで検出して上書きを拒む。前回使った関係資料を欠く再送は `migration_selection_incomplete` で拒むため、同じ選択集合で再実行する。

## 退避と復元

```sh
continuity-concentrator export --store /absolute/store --output /absolute/backup.json
continuity-concentrator init --store /absolute/restored-store
continuity-concentrator import --store /absolute/restored-store --file /absolute/backup.json
continuity-concentrator check --store /absolute/restored-store --project legacy
```

exportの指定先が既存なら上書きしない。完全なJSONを一時ファイルへ書き、同期後に公開する。importはJSONの退避データ又は成功したexport応答包を受け、初期化済みの空Registerにだけ復元する。保存済み全revision、原文snapshot、projectの移動履歴、store UUIDを保存し、同じ短縮handleも復元する。履歴の不整合・欠落・snapshot hash不一致があれば全体拒否する。

authoring用capture/request入力は16MiB上限だが、importは自分自身の大きな退避データも扱えるようこの上限を持たない。実メモリ・空き容量は必要。電源断、ネットワーク共有、複数ホスト書込の保証へは広げない。

移動後の原資料ルートは勝手に推定しない。`relocate --project legacy --new-root /new/root --expected-root /old/root` で明示する。個別資料の移動には `--ref UUID --new-path relative/path --expect REVISION` を使い、元snapshotと同じbytesを確認してUUIDを維持する。原資料が削除されていても `read UUID --revision N --evidence-index 0 --stored-source` から保存当時の完全行を再取得できる。
