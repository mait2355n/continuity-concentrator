---
schema_version: continuity-code-note/v1
entity_id: ccff0629-706d-420f-be85-af481e607828
source: v1_cli.py
source_sha256: a4457d9a28be29a2ddecee36670f76f9edd9f37bf8f5a4dfa9e28bafb6d1c391
status: inferred
---

# v1操作をCLI引数へ写す

## 役割

[v1_cli.py](v1_cli.py) は現行v1の操作をコマンド引数とJSON/YAML入力へ接続する。検索・保存の業務処理はservice.invokeへ渡し、CLI固有の入力読取・backup出力・終了値を扱う。トップレベルのargparseはcli.pyが所有する。

## 構成

`demo` と `resume-consultation` は台帳を使わず、どちらも `consultation_response` に渡す。通常入力は JSON を先に読み、JSON の構文に当たらない場合だけ YAML として読む。重複した JSON キーや表現できない値は書込前に拒む。`_emit` で v1 の標準出力を UTF-8 に揃える。

`V1_COMMANDS` と `add_parsers` が各操作の引数を定義する。`_input` は著述・patch・構造化requestを読み、`_backup_input` は全履歴backupを読む。`_write_new` はexport先を既存ファイルに重ねず公開する。`run` がNamespaceを操作引数へ写し、importをrestoreへ変え、service.invokeの結果を正規JSONで出力する。

隣接説明の三コマンドcode-note-init/read/syncもV1_COMMANDSへ登録し、add_parsersでそれぞれの引数を定める。runには専用の分岐を増やさず、argparseが作るpath・expected_revision等を共通経路で渡す。

## 入出力

`guide` は `--text`、`--term`、`--file` のどれか一つを取り、台帳を使わずに共通の読取処理へ渡す。`demo`、`resume-consultation`、`bundle` は `--guide` があれば参考語を添える。

`note` は `--text` または `--file` を一つだけ受ける。標準入力やファイルからは `_input_text` で改行を保って読み、構造化入力として解釈しない。`dependents` は起点の参照と任意の深さ、出力予算を渡す。

台帳操作には `--store` 又は `CONTINUITY_STORE` が必要。`--file -` は標準入力で、通常のJSON/YAML入力は16MiBまで。importのbackupはこの著述用上限を継承せずJSON全体を読む。captureはrecord、updateはpatchと任意のhash表、requestは指定operationへの構造化引数になる。

`resume-consultation` は台帳に接続する前に分岐し、`_consultation` が `_input_text` で読んだJSONを[発言の照合](consultation.py.cc.md)へ渡す。`--project` と `--topic` を入力と照合する。通常の成功応答と同じ範囲で `--max-bytes` を受け付ける。

v1 の標準入出力のバイト列を明示的に UTF-8 で扱う。標準入力は16 MiBまで読み、上限超過や不正なバイト列を拒む。標準出力には応答と末尾の改行を返す。`StringIO` で直接呼び出す場合は文字列を読み書きする。旧 v0 の出力は従来のまま。

通常は `continuity-result/v1` を標準出力へ一行の正規JSONと改行で返す。操作成功は終了値0、操作失敗は1。argparseによる引数形式拒否は呼出元の解析段階で終了値2となる。export --outputはbackupのdataをファイルへ書き、出力path・bytes・sha256を応答する。

code-note-init/read/syncは全て `--project` とroot相対の `--path` を要求する。readは `--max-bytes` を受け、syncは `--expect`、`--expected-note-sha256`、`--expected-source-sha256` を必須とする。期待改版0は新規、既存ならreadで得た改版を渡す。initは隣接文書だけを作り、syncは台帳だけを変更する。

## 守る条件

- storeを暗黙に作成・切替しない。初期化は明示init。
- updateの期待根拠hash表はファイルから読み、patchと標準入力を取り合う `--expected-sources -` を拒む。
- export先の既存ファイルを上書きしない。同じディレクトリの一時ファイルへ書いてfsyncした後、hard linkで新規公開する。
- 台帳操作の予算・記録の比較更新・root制約をCLI側で別実装しない。引数をserviceへ渡し、共通の結果包で成否を扱う。`resume-consultation` は台帳を使わず、共通の相談処理で成功応答全体を計量する。
- code-noteのhashをCLIが自動で読み替えたり、期待改版を補ったりしない。利用者の観測値をそのまま共通層へ渡し、古い説明や読取後の変化を拒めるようにする。

## 依存・関連

[cli.py](cli.py.cc.md)から呼ばれ、[service.py](service.py.cc.md)へ渡す。[records.py](records.py.cc.md)の正規JSONとPyYAMLを使う。利用例は[v1利用手順](../../docs/v1-usage.md)、部分更新は[理解記録の訂正](../../docs/code-maintenance.md)を参照する。

隣接文書の著述・観測・同期の順序は[コードの隣に理解を置く](../../docs/code-notes.md)にある。

## 変更時の確認

新操作ではparser、引数の宛先名、runの変換、serviceの署名を照合する。ファイル入力と標準入力、入力過大、JSON/YAMLの不正、既存export先、importの裸backupと成功結果包を試す。標準出力へ診断を混ぜてJSONを壊さない。

code-note-syncの必須引数欠落と型誤りは引数解析、正しい形の古いhashと改版は操作失敗として区別する。code-note-readの小さな予算で本文の一部だけを成功出力しないことも確認する。

## 未確認

入力を正常に読めても、記述内容の妥当性や人間受理は確認されない。配布先でCLIがどの実行環境・storeに結び付いているかは、起動状態を別に調べる必要がある。
