# 未決の相談を再開する

地図の目印に編集者と案内係がそれぞれ橋を提案し、案内係だけが撤回した。製図係は水門を水車に訂正し、編集者がその案を引用した。[架空の発言記録](../examples/consultation.json)を使い、リポジトリのルートで次を実行する。

```sh
continuity-concentrator resume-consultation --project demo --topic map --file examples/consultation.json
```

標準出力は [`continuity-result/v1`](schemas/continuity-result-v1.schema.json) の JSON 一件。`ok` が `true` なら、`data.successor` の「目的」「未決の問い」「比較中の案」を後任に伝える。たとえばこう書ける。

> 散歩道の分岐を見つけやすくするため、地図にどの目印を載せる？　今は編集者の「橋」と製図係の「水車」を比べている。

以前に出た「井戸」は発案者も今の扱いも不明で、`data["以前の案・現状未確認"]` に分かれる。元の発言は各案の `発言` と `data.evidence.events` の `id` で辿れる。引用した編集者に水車の案を帰属させたり、採用と見なしたりしない。現在も比較中と確認できた案は、発案者が不明でも「発案者」を「未確認」として比較に残せる。

`--guide` を加えると、[共通語彙の案内](guidance.md)が `data.guidance` に付く。未決の問いや比較中の案は変わらない。

## MCP から再開する

`continuity_query` に `operation: "resume_consultation"` と下の引数を渡す。`document` は JSON オブジェクトかその本文。ファイル名から資料を読み込むことはない。台帳を用意せずに試すときは、CLI の `continuity-concentrator demo` で同梱例の結果と比べられる。

| 引数 | 値 |
| --- | --- |
| `project_id`、`topic_id` | 文書の案件と話題。例では `demo` と `map` |
| `document` | [発言記録](../examples/consultation.json)の内容 |
| `max_bytes` | 成功応答全体の予算。既定は32768バイト |

発言の役割をまだ決めたくなければ、[本文だけを残す](notes-and-uses.md)こともできる。

## 入力を用意する

一つの案件と話題について、出所と発言を確認した人かエージェントが UTF-8 の JSON を作る。`--file -` で標準入力も使える。このコマンドの標準入力と標準出力は、Python の文字コード設定にかかわらず UTF-8 を使う。入力に不正なバイト列があれば `input_or_output_error` を返す。CLI は会話の自動取得、自然文からの役割判定、台帳の読書きを行わない。

- `project_id` と `topic_id` をそれぞれ `--project` と `--topic` に合わせる。`source` には元の資料と版を識別できる名前を入れる。CLI はこの名前を開かない。
- `owner` は相談の決定者を示す。各人に固有の呼称を使い、同名の人は区別する。`through` は読み取った範囲の末尾の発言 ID で、最後の `ask` の `id` と一致させる。
- `tail_verified` は相談の末尾まで確かめたときだけ `true` にする。続きの有無が分からなければ `false` にする。この場合、`successor` は空になり、最後に比較していた案も「以前の案・現状未確認」に入る。
- `events` は発言順の配列で、最後の問いを含めて1～200件。各項目に固有の `id`、発言者 `by`、論点 `scope`、発言の働き `act` を置く。入力全体は16 MiBまで。
- 文字列は印字できる1～16000文字とし、前後の空白や制御文字は含めない。全角空白（U+3000）は `label`、`purpose`、`question` の文中だけで使える。全角空白を半角には変換しない。

| `act` | 追加する欄と意味 |
|---|---|
| `propose` | 案ごとに新しい `idea` と案の内容 `label` を置く。発言者が発案者。 |
| `mention` | 同じく新しい `idea` と `label` を置く。発案者は未確認。言及した人も不明なら `by` は `null`。 |
| `quote` | `idea`、対象の発言 ID `target`、引用先と一致する `label` を置く。発案者や案の版は変わらない。 |
| `correct`、`withdraw` | 元の発案者が `idea` と `target` を指定する。訂正には新しい `label` も要る。 |
| `adopt`、`reject` | 決定者が発案者の分かる案の `idea` と `target` を指定する。採用はその論点を閉じ、不採用はその案を外す。 |
| `ask` | 末尾に一度だけ置く。決定者の目的 `purpose`、未決の問い `question`、比較中の案 `compare` と以前の案 `previous` を指定する。両方とも発言 ID の配列で、該当がなければ空にする。 |

`target` と問いの両配列は、同じ論点の案を示す直近の提案、言及、訂正の発言 ID を指す。例では訂正後の水車は `e5` で、訂正前の `e3` や引用した `e6` は使えない。問いで指定しなかった案の採否は推測しない。

## 発案者と判断の対象を原文まで辿る

成功時の `data.evidence` に元資料の名前、確認した範囲、発言者、変更と判断の対象が残る。末尾の問いについては発言 ID、発言者、論点、働きだけをここに残す。発言者や採否を最初から誤記した場合、入力の中で辻褄が合えば見抜けない。原文と照らして訂正し、対象を決められない場合は判断を保留する。

発言の不足や矛盾では `ok` が `false`、`error.code` が `invalid_consultation` となり、途中の表示は返さない。`error.detail.event_number` があれば1始まりの発言順を示す。応答の既定上限は32768バイト。`budget_too_small` なら `--max-bytes` を最大4194304まで増やせる。終了値は[公開契約](v1-contract.md)を参照。
