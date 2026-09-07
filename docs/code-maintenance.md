# 理解記録の選択と訂正

理解記録を選び、保存時から変わった根拠を確認し、必要な説明だけ訂正するための追加操作。CLIとMCPは同じサービスを使う。原資料は読取対象で、これらの操作では編集しない。

## 候補から説明へ

```sh
continuity-concentrator search --project my-project --query '保存の競合' --view index
continuity-concentrator bundle --project my-project --task '競合時の挙動を確認する' --ref RECORD_UUID
```

`search` の既定値 `surface` は従来どおり復帰面を返す。`index` は `entity_id`、`handle`、`label`、`kind`、`status`、`scope`、`revision`、`context`、`score`、`selection_reason` を返す。照合対象・順位・件数は変わらない。索引は候補選択用で、説明の充足や鮮度を判定しない。

## 保存根拠との違いを確認する

```sh
continuity-concentrator source-changes --project my-project RECORD_UUID \
  --context-lines 3 --max-bytes 32768
```

`source_changes` の引数は `project_id`、必須の `refs`（1〜200件）、任意の `paths`、`context_lines`（整数0〜10）、`max_bytes`。CLIでは `--path relative/path` を繰り返して位置を絞る。`paths` 省略時は選択記録の全根拠、空配列なら観測なし。

成功時の `data.schema_version` は `continuity-source-changes/v1`。`records` は記録の表示参照 `label・uuid`・版・`source_ids`・観測しなかった根拠数を持つ。`sources` は位置と保存hashの組ごとに一件になり、`owners` に記録参照と零始まりの根拠番号を列挙する。同じ位置でも保存版が違えば別項目、同じ内容でも位置が違えば別項目になる。`source_id` は応答内の一時的な照合名で、永続識別子ではない。

状態は `current`、`changed`、`missing`、`unreadable`。`changed` だけに保存時から現行への統一差分 `diff` を付ける。差分は読解の補助で、改行を含めたbyte変更を示すが、適用可能なパッチを保証しない。保存原文のhash整合性も確認する。存在しない記録は `missing`、選択した記録に登録のない指定位置は `missing_paths` に残す。

最大200組の根拠まで比較する。原資料は一位置ずつ観測し、複数ファイルを同時点で固定する仕組みではない。根拠本文と同じくUTF-8、1 MiB以内、登録root内の通常ファイルに限定し、symlinkを拒む。root自体が利用不能なら操作は失敗する。特定根拠の欠落・読取不能は他の観測結果と共に返す。成功応答全体が予算を超えたら `budget_too_small` となり、差分を途中で省略した成功は返さない。対象位置を絞るか予算を増やす。

ハッシュの変化は説明の誤りを意味しない。例えばコメント追加でもファイル全体に依存する記録は確認候補になる。差分を踏まえて意味改訂が要るか判断する。未登録依存の変化は検出できず、依存記録の版や置換の確認は `bundle` の役割になる。

## 全記録を再搬送せず訂正する

MCPの例。`CURRENT_HASH` は直前に確認した根拠のSHA256へ置き換える。

```json
{
  "operation": "update",
  "arguments": {
    "project_id": "my-project",
    "ref": "RECORD_UUID",
    "expected_revision": 1,
    "patch": {"record_surface": {"current_state": "確認した変更を反映した説明。"}},
    "refresh_evidence": true,
    "expected_source_hashes": {"src/rules.py": "CURRENT_HASH"}
  }
}
```

`patch` は著者入力欄のみを受け付ける。省略した欄は旧版から保持する。`record_surface` の子項目だけ部分置換し、他の配列・物体・値は全体置換する。配列を空にするなら明示的な `[]` を渡す。`entity_id`、`project_id`、`schema_version`、管理用の版・時刻は指定できない。成功時は `data.record` に更新後の浅い面を返す。

`expected_revision` は必須。取得時点と書込時点の両方で最新版を照合し、競合は `revision_conflict` で拒む。旧版は不変。同じ内容なら版を増やさない。根拠刷新なしの文章訂正には `refresh_evidence` と `expected_source_hashes` を省く。

`refresh_evidence: true` なら、patch適用後の全根拠位置と一致するhash表が必須。同じ位置の重複は一項目にまとめる。現行原資料が観測したhashと違えば `source_changed` で記録を変更せず拒む。今回の観測と同じhashを持つ既存根拠は保存観測時刻も保持する。刷新時には位置だけの根拠入力も使えるが、刷新なしでは完全な保存snapshotが必要となる。確認した意味を自動判定する機能ではない。

関係を置換するなら各要素に観測済み `revision`、未確認なら明示的な `null` を渡す。`update` は依存先の版を自動固定しない。関係を省略すれば既存の固定版が残る。

CLIではpatchとhash表をJSONまたはYAMLファイルにする。

```sh
continuity-concentrator update --project my-project RECORD_UUID --expect 1 \
  --file correction.json --refresh-evidence --expected-sources observed-hashes.json
```

`--file -` は標準入力を使える。hash表はファイルを指定する。更新操作は返却予算を取らず、書込後に予算超過で失敗したように報告しない。MCPでは `update` を `continuity_write`、`source_changes` を `continuity_query` へ渡す。

従来の `capture` は全置換を維持する。省略した本文・必須指定・出自などは補完されず、`resolve` の返却だけで全記録を再構成できない。既存の `capture --refresh-evidence` は観測hashの条件を持たないため、確認後変化の拒否が必要な更新では `update` を使う。
