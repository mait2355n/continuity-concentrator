---
schema_version: continuity-code-note/v1
entity_id: 713dc33e-cbc6-44ca-94f5-fdfec108d00d
source: code_notes.py
source_sha256: 4455d107a755cf527d85f6cbee8531fcb43233b5354845e89eda66cce1b19fff
status: inferred
---

## 役割

コードと同じ場所に置く説明文書を扱う。`path.cc.md` を説明の編集元とし、普通の Markdown を直接読める状態で保つ。確認したコードと説明の原文を、明示同期で台帳へ版付きの写しとして保存する。雛形やハッシュ一致から意味の正しさを認定しない。

## 構成

- `init_note` はコードを観測し、七節が未記述の draft を隣へ排他的に作る。一時ファイルへ完全な内容を書いた後、同じディレクトリ内で hard link を作って公開する。既存文書を上書きしないため、通常の置換保存は使わない。
- `read_note` は `_pair` でコードと説明を読み、文書が確認したコード版と現在の版を比較する。台帳の著者欄・根拠も照合し、コードの差と台帳の差を別々に返す。
- `sync_note` は観測した二つの SHA256 と台帳改訂を照合し、同一性検査から保存まで一つの書込取引で進める。同内容は改版しない。
- `_UniqueLoader` と `_parse` は重複キー、許可外項目、不正型、UUID、状態、関係の明示改訂を検査する。`_sections` はコード柵内の偽見出しを数えず、七つの非空な第二階層節を取り出す。
- `_payload` は役割・構成・変更時の確認を復帰面へ、守る条件を契約へ、未確認を不確実性へ写す。本文全体と二ファイルの原文は別に保持する。同じ位置・ハッシュの根拠の観測時刻を再利用する。
- `_identity_check` は別由来のUUID、同じ位置の別UUID、生存する旧文書との複製を拒む。`_exists_without_links` は読めない旧位置を「消えた」と扱わない。`_latest` は台帳全体の最新レコードを読む。
- `_snapshot` と `_assert_files_current` は観測時と取込時のバイトを確認する。`_assert_root` は台帳の登録rootが観測後に移設されていないか確かめる。

## 入出力

`init_note(service, project_id, path)`、`read_note(service, project_id, path)`、`sync_note(service, project_id, path, expected_revision, expected_note_sha256, expected_source_sha256)` が公開接続用の入口。返すのは `continuity-code-note-result/v1` のdataで、[service.py](service.py) が成功・失敗の包とreadの完全応答予算を担当する。

`path` は登録rootからの相対位置。UTF-8の通常ファイルと隣接文書を読み、リンクを辿らず、一ファイル1MiB以内に限る。initだけが新規 `.cc.md` を作り、syncだけが台帳のレコードを追加する。readは書かない。syncはファイルを書き換えない。

文書の不正は `code_note_invalid`、既存文書への作成は `code_note_exists`、説明に記されたコード版が古い場合は `code_note_stale`、位置・UUIDの衝突は `code_note_conflict`。観測後の変化は `source_changed`、台帳版の不一致は `revision_conflict`。原資料の位置・型・読取の失敗は既存の原資料エラーを使う。

## 守る条件

- 編集元のMarkdownを台帳から逆書込しない。initでコードや既存説明を上書きしない。
- 七節・明示UUID・隣のコード名・確認したコードhash・状態を要求する。draftの未記述を記述完了と扱わない。
- 同期には観測した台帳版と二ファイルのhashが必要。古い文書のhashだけを信頼して取り込まない。
- 同期の同一性検査と版比較・追加を同一書込取引に置く。無変更時は観測時刻も改訂番号も増やさず、旧版を改変しない。
- 対の移動では同じUUIDを保持し、旧文書が残る場合は複製として拒む。登録位置とは別に未登録文書を全走査する機能は持たない。
- `normalize_record` の既存契約、作成時刻保持、更新時刻の逆行防止を守る。private SQLがあるため、台帳の保存構造変更時にはこのモジュールも照合する。

## 依存・関連

[register.py](register.py) の `_connection`、`_project`、`_insert_record` と records表に局所的に接続する。位置の別UUID衝突を版比較と同じ取引で拒むための結合であり、Registerの変更時に再確認を要する。[records.py](records.py) の正規化と既存状態・関係契約を再利用し、[sources.py](sources.py) のディレクトリ記述子に固定した読取とサイズ制限を使う。

公開接続は [service.py](service.py)、[v1_cli.py](v1_cli.py)、[mcp_server.py](mcp_server.py)。運用と書式は [コードの隣に理解を置く](../../docs/code-notes.md)、版・履歴は [v1契約](../../docs/v1-contract.md)、独立した公開操作試験は [test_code_notes.py](https://github.com/mait2355n/repository-tests/blob/main/continuity-concentrator/tests/test_code_notes.py)。リンクはソース配布の配置を基準とする。

## 変更時の確認

実CLI・MCPから作成、手書き説明、読取、同期、無変更再同期、一般の台帳編集との競合を通す。コードのみ／説明のみの変更が別々に表示され、古い観測hashと説明版が拒まれること、旧原文が履歴に残ることを確かめる。

対の移動・複製・root移設、既存文書、重複YAMLキー、コード柵内の見出し、リンク・範囲外・大きすぎる資料を試す。initの途中書込失敗や並行する作成で既存文書・不完全ファイルを残さないことを確かめる。入力や返却を変えたら二つのcode-note schema、CLI/MCP、運用文書も合わせる。

## 未確認

この文書はコードを読んだエージェントの説明で、利用者による運用受理はまだない。ハッシュの一致は説明の正しさ、関係の網羅性、外部事実の鮮度を示さない。複数ファイルを同一瞬間で固定する取引や、ファイルシステム変更の全競合を防ぐ仕組みではない。ファイル数・台帳数が大きい環境での全最新レコード走査の性能、別OSやhard linkを作れないファイルシステムでの運用は未確認。
