---
schema_version: continuity-code-note/v1
entity_id: 5069470c-b938-4c97-a591-db5a8fb6a70d
source: consultation.py
source_sha256: 495ccff09e2417e02e233852cdb5c6748c2ca86db775f05dbd4302f8134bfbdc
status: inferred
---

# 未決の相談に残った案を発言から辿る

## 役割

[consultation.py](consultation.py) は一つの相談で誰が何を提案し、何を訂正・撤回・採否判断したかを、明示された発言順に照合する。台帳や会話履歴は取得しない。

## 構成

`consultation_response` は CLI と MCP で共通の入口。指定された JSON と案件・話題を突き合わせ、応答の全体を UTF-8 バイト単位で計量する。入力オブジェクトを受けた場合は正規 JSON にしてから計量する。

`_unique` が JSON の重複キーを拒み、`_event` が発言の働きに応じて欄を確認する。`resume_consultation` は初出の発言、各案の現行の発言、採用で閉じた論点を分け、末尾の問いに挙がった案を表示する。

## 入出力

JSON 文字列、案件 ID、話題 ID を受け取る。`successor` に目的、未決の問い、比較中の案を返す。「以前の案・現状未確認」と `evidence` は別欄。入力の不足や矛盾では `invalid_consultation` を返すための例外を送る。

## 守る条件

任意の `guide` は真偽値だけを受け付ける。成功した相談結果から[参考語](guidance.py.cc.md)を選び、応答予算に含める。末尾に未確認の続きがあり得るときは確認範囲の語だけを出す。

- 同じ文面でも発案者ごとに案を分ける。引用や言及から発案者と採否を補わない。
- 案、目的、問いの文中では全角空白（U+3000）をそのまま保つ。前後の空白、制御文字、識別子内の全角空白は拒否する。引用を照合するときも全角と半角の空白を区別する。
- 論点、案、現行の発言を照合し、訂正・撤回は元の発案者、採否は決定者と発言者が一致する場合に限る。訂正前の発言や撤回した案を参照し直しても復活させない。
- 末尾が未確認なら `successor` を空にする。過去に比較した案を現在の選択肢にしない。

## 依存・関連

[CLI](v1_cli.py.cc.md) はファイルや標準入力と終了値を扱う。[MCP](mcp_server.py.cc.md) は依頼に含めた JSON を渡す。案件 ID の形式と例外は[記録の契約](records.py.cc.md)に従う。[入力例と使い方](../../docs/consultation.md)に各発言の条件がある。

## 変更時の確認

[試験](https://github.com/mait2355n/repository-tests/blob/main/continuity-concentrator/tests/test_consultation.py)で、同名の片方だけの撤回、訂正後の引用、本人の判断、別の論点、履歴の欠落を対照する。ファイルと標準入力で結果が変わらず、予算不足では途中の結果を返さないことを確かめる。

## 未確認

発言の帰属、出所の真正性、原文と役割の対応、履歴の網羅性は入力者が確かめる。検査結果から本人の受理や実行許可は導けない。
