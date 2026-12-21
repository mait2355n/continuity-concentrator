---
schema_version: continuity-code-note/v1
entity_id: 2c8afae5-8894-4c0f-a64a-08df0a2bdd2f
source: vocabulary.py
source_sha256: 8a622d6f57e5fc890e68774d55ec7d203138a6cfe1f54b4d547fc23460656d53
status: inferred
---

# 共通語彙の固定版を読む

## 役割

[vocabulary.py](vocabulary.py) は [Work Vocabulary の語義と制作例](../../docs/work-vocabulary/README.md) を、出所と対応が分かる形で読み込む。

## 構成

`decode` は語彙集と用例集の形式、キー、項目間の参照を確認する。`lock_for` が指定のコミットと二つのファイルから版とハッシュをまとめる。`load` は使用するバイト列をロックと照合する。

## 入出力

出所、語の識別子別の項目、用例の識別子別の項目を返す。ファイルが不足したり照合が不成立になったときは `vocabulary_unavailable` を返す。

## 守る条件

呼出し側から語彙集のパスを取らない。取得した資料に対する命令実行や通信、利用者の台帳の読書きを行わない。

## 依存・関連

[資源の位置](paths.py.cc.md)と[選択処理](guidance.py.cc.md)に関わる。更新時は[開発手順](../../CONTRIBUTING.md)に従い、共通語彙側の確定した版と照合する。

## 変更時の確認

固定した二つのファイルを一方ずつ壊した場合、対応する識別子がない場合、配布物の中から起動した場合を試す。

## 未確認

ローカルの照合だけでは上流の最新状態や定義の採否は分からない。
