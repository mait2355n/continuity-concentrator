# コードの隣に理解を置く

`service.py` の説明を `service.py.cc.md` に置く。コードを見つけた場所で、役割、内部構成、入出力、守る条件、依存先、変更時の確認、未確認事項を読めるようにする。説明は普通のMarkdownなので、CCや台帳がなくても読める。コードと付属文書を同じ変更履歴へ含め、移動や引継ぎでも対として扱う。

付属文書が説明の編集元で、台帳には明示操作で版付きの写しを保存する。台帳から文書へ自動で書き戻すことはない。共通の設計理由はMarkdownの相対リンクで繋ぎ、各ファイルにはその部品固有の説明を残す。台帳の関係も必要なら、文書冒頭の `relations` に既存のtype/ref/revisionを記す。

## 作成して読む

既存の[v1の使い方](v1-usage.md)に従って、保存先とプロジェクトを用意する。以下の `CC_STORE` は台帳ディレクトリ、`CC_PROJECT` は登録済みプロジェクトID。`--path` は登録rootからの相対コード位置を指定する。

```sh
continuity-concentrator code-note-init --store "$CC_STORE" \
  --project "$CC_PROJECT" --path src/service.py
```

`src/service.py.cc.md` が新しくできる。既存ファイルを上書きせず、コード本文も編集しない。雛形は `draft` であり、意味を抽出済みの説明ではない。人間またはエージェントが実コードを読んで、七つの節へ具体的な説明を書く。

|節|書くこと|
|---|---|
|役割|この部品が引き受ける責任と、その境界|
|構成|関数・型・処理段階などの役割と、組合せ|
|入出力|受け取る値、返却、副作用、失敗する条件|
|守る条件|変更しても保つ挙動と例外。箇条書きで書ける|
|依存・関連|接続する部品、共通設計、関連する試験への相対リンク|
|変更時の確認|変更時に読む箇所、守る理由、行う検査|
|未確認|説明だけでは保証できない範囲。無いと判断した場合もその宣言を書く|

コードのパスを指定して説明を取得できる。

```sh
continuity-concentrator code-note-read --store "$CC_STORE" \
  --project "$CC_PROJECT" --path src/service.py
```

返却の `markdown` が本文、`sections` が七節の内容。`source_state` は文書が確認したコードと現在のコードの一致、`register_state` は文書から作る写しと台帳の一致を表す。

- `source_state: current` / `changed`: コードのハッシュが一致／変化した。
- `register_state: absent` / `current` / `changed`: 未取込／台帳の著者欄・根拠と一致／差がある。
- `record_revision`: 台帳の観測版。未取込なら `null`。

コード変更後も本文は読めるが、`changed` を現行説明の保証として扱わない。台帳に未反映の文書訂正も、この入口で確認できる。`--max-bytes` は成功応答全体の正規JSON UTF-8バイト予算で、既定32,768、512から4MiB。本文を切り詰めて成功にはせず、超過時は `budget_too_small` を返す。

## 確認した説明を台帳へ保存する

本文を編集・確認した後に再度readする。その返却の `note_sha256`、`source_sha256` を、それぞれ `NOTE_SHA256`、`SOURCE_SHA256` に設定して渡す。`--expect 0` は新規で、既存なら取得した `record_revision` を使う。

```sh
continuity-concentrator code-note-sync --store "$CC_STORE" \
  --project "$CC_PROJECT" --path src/service.py --expect 0 \
  --expected-note-sha256 "$NOTE_SHA256" \
  --expected-source-sha256 "$SOURCE_SHA256"
```

台帳へは既存のnote形式で、浅い説明、本文全体、契約、未確認、関係、コードと文書の保存原文を取り込む。以後は既存のsearch/bundle/resolve/historyから使える。同内容の再同期では改版しない。同期はコードと付属文書を書き換えない。

コードを変更したら、その影響を説明へ反映する。説明がそのまま成立する場合も理由を確認してから、冒頭の `source_sha256` を確認した現在の値へ合わせる。文書記載の値が古いままなら `code_note_stale`、read後にどちらかのファイルが変わったら `source_changed`、台帳の版が変わったら `revision_conflict` で同期を拒む。

ファイルのハッシュ一致は意味の訂正を検証しない。根拠の値だけ合わせても、古い説明が正しくなるわけではない。`status` も著者の宣言であり、同期成功から人間の受理へ昇格しない。

台帳側を別途編集した場合は `register_state: changed` を確認し、必要な訂正を付属文書へ戻してから同期する。同期は、指定した版に対して付属文書の内容を選び直す明示操作である。一般のupdate/captureで台帳を変えたことは、付属文書へ自動反映されない。

## 名前変更・移動・同一性

文書冒頭の `entity_id` は説明のUUIDで、コードの名前や内容ハッシュとは別。対をディレクトリ移動する場合も保持する。コード名を変えたら、付属文書の名前と冒頭の `source`（コードのファイル名）を合わせて訂正する。

旧位置の付属文書が消えており、同じUUIDと観測版を使う場合は、同期で位置を更新して台帳履歴を保持できる。旧文書がまだ存在する場合は、同一性をコピー先へ勝手に移さず `code_note_conflict` にする。別の説明として分岐させる場合は新しいUUIDにする。同じ位置の別UUIDや、無関係な既存記録のUUIDとの衝突も拒む。未登録の全ファイルを走査して複製を発見する機能ではない。

プロジェクトroot全体の移動には既存のrelocateを使う。文書の相対リンクも移動後に確かめる。

## 公開契約

このリポジトリに付属する説明の相対リンクはGitHub、clone、sdistのソース配置を基準にしている。wheelにも説明を同梱するが、設計文書は `continuity_concentrator/_assets/docs` に入るため、ソース配置と同じ相対リンクで全資料を辿れるとは限らない。改修時にはソース一式を取得して参照する。

成功は `{schema_version: "continuity-result/v1", ok: true, operation, data, error: null}`、失敗は同じ包で `ok: false, data: null, error: {code, message, detail, hint}` を返す。`detail` は構造化した失敗情報、`hint` は次の対処。操作ごとのdataは以下のschemaとv1契約に従う。

CLIは上記三コマンド。構造化操作は `code_note_init`、`code_note_read`、`code_note_sync`。MCPはreadを `continuity_query`、init/syncを `continuity_write` へ渡す。initだけが登録root内へ新しい隣接文書を作る。読取工具からinit/syncを呼ぶと `operation_not_allowed`。

入力の型・必須引数・ハッシュ形式が違えば `invalid_argument`、不正な文書は `code_note_invalid`、既存隣接文書へのinitは `code_note_exists`。相対位置・UTF-8・通常ファイル・1MiB上限・symlink拒否は既存の原資料境界に従う。原資料の失敗は既存source系エラー、作成時のOS書込失敗などは既存の `operation_failed` で返す。複数ファイルの観測は同一瞬間を固定するものではない。

成功・失敗は既存の `continuity-result/v1` 包。stdoutは正規JSONと末尾改行、stderrは診断、終了値は成功0・操作失敗1・引数形式誤り2。三操作のdataは `continuity-code-note-result/v1` で、[結果schema](schemas/continuity-code-note-result-v1.schema.json)に定める。文書冒頭は[metadata schema](schemas/continuity-code-note-v1.schema.json)に従い、重複キー、許可外キー、不正型、必須節の欠落・重複も拒む。詳細なservice引数は[v1契約](v1-contract.md)を参照する。
