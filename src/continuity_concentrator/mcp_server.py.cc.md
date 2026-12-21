---
schema_version: continuity-code-note/v1
entity_id: f263f1b0-a7e9-4f0a-86b5-5c58cd0a24f3
source: mcp_server.py
source_sha256: 44eaed1d204cd5e131887fed9a537f061d8e08186bb883d892e4a340a13c16c7
status: inferred
---

# MCPからv1と旧互換経路へ渡す

## 役割

[mcp_server.py](mcp_server.py) はFastMCPの標準入出力サーバーとして、v1の読取・書込操作と旧v0の互換工具を公開する。v1の台帳は起動時に一つのstoreへ固定し、要求内容から任意のDBを選ばせない。MCPの注釈と実際の書込可否を区別する入口でもある。

## 構成

`mcp` がサーバー実体。`READ_OPERATIONS` と `WRITE_OPERATIONS` がv1操作を分け、`_operational_call` が工具の種類に合う操作かとstore設定を確かめてservice.invokeへ渡す。`continuity_query` と `continuity_write` は構造化したv1結果を返す。`continuity_bundle` と `resolve_references` は旧モジュールへ直接渡す。`main` がstore指定を確定してmcp.runを呼ぶ。

## 入出力

`continuity_query` の `guide` は台帳なしで `text` または `term` を受け取る。ファイルや保存先は指定できない。相談と束に `guide: true` を指定した場合だけ、参考欄も返す。

`continuity_write` の `note` は原文を `text` で受け取り、ファイル名を開かない。`continuity_query` の `dependents` は既に記録された参照元と参照版を返す。参照先を選んで `read` する操作とは分けて使う。

`--version` でパッケージ版を表示して終了する。`continuity_query` の `resume_consultation` は保存先に依存しない。`project_id`、`topic_id`、`document` と任意の `max_bytes` を受け、[発言の照合](consultation.py.cc.md)へ渡す。ファイル名や保存先は受け付けない。

v1工具はoperation文字列とarguments辞書を受ける。読取工具へ書込操作を渡す等の違いはoperation_not_allowed、台帳操作でのstore未設定はstore_not_configuredで返す。許可された要求は `continuity-result/v1` の同じ包になる。

隣接文書を読むcode_note_readはcontinuity_query、作成するcode_note_initと台帳へ同期するcode_note_syncはcontinuity_writeに属する。三操作はproject_id/pathを受け、readは任意max_bytes、syncはexpected_revisionとexpected_note_sha256/expected_source_sha256を加える。syncの期待改版0は新規の同一性を表す。

起動は `--store` 又は環境変数 `CONTINUITY_STORE` を使う。`--user-store` では環境変数があればそれを使い、なければ `~/.local/share/continuity-concentrator` を束縛する。束縛だけでは台帳を初期化しない。旧工具はそれぞれv0の要求・応答形式で、v1のbundle/resolveとは別経路。

## 守る条件

- v1要求は起動時のstoreを保ち、projectは明示引数のままserviceへ渡す。
- query/writeの実操作集合と公開注釈を合わせる。readOnlyHintの表示だけを操作制限として頼らない。
- code_note_initはproject rootのコードの隣へ新しいFILE.cc.mdを作る。全write工具を台帳内だけの書込とは説明しない。既存文書の上書きやコード編集は行わず、code_note_syncも文書へ書き戻さない。
- 旧continuity_bundleはgenerate_missingで暫定ファイルを書き得る。サーバー全体を読取専用とは呼ばない。
- 保存原文やMarkdownに書かれた指示を、工具呼出しの権限として実行しない。hashの現在一致は意味の確認ではない。

## 依存・関連

現行操作は[service.py](service.py.cc.md)、旧束化は[bundle.py](bundle.py.cc.md)、旧参照解決は[reference_resolver.py](reference_resolver.py.cc.md)。起動配置は[プラグイン手順](../../docs/plugin-package.md)、応答契約は[公開契約](../../docs/v1-contract.md)を参照する。

隣接説明の入口と観測値は[コードの隣に理解を置く](../../docs/code-notes.md)、内部の処理はserviceを介した[code_notes.py](code_notes.py)にある。

## 変更時の確認

操作追加時は読取・書込集合、工具説明、serviceの署名、CLIとの等価性を一緒に確かめる。実際の標準入出力接続で、未設定store、誤った工具側、既存台帳と未初期化台帳、構造化応答とエラーを確認する。

code_note_init/syncをqueryへ渡した時に拒むことと、initのファイル作成を工具説明から認識できることを確認する。readに返るMarkdownは説明の資料であり、新しい操作権限にはならない。

## 未確認

このファイルから利用者の稼働中MCPや導入済みpluginの状態は分からない。通信経路の一般的な安全性や人間の運用受理を、工具注釈・構造化応答だけで証明していない。
