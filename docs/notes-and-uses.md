# 一文を残し、あとでその使い道を確かめる

例では、案内係が残した一文を製図係が読み、橋を地図の目印にする。後日、橋の通行止めが判明する。通行できなくても目印に使えるかもしれない。ここで調べるのは、誰がどの版を参照していたかまで。

以下は macOS または Linux のシェルと Python 3 を使い、同じシェルで上から試せる。保存先を一時ディレクトリに限定する。

## 1. 原文を残す

```sh
work=$(mktemp -d)
mkdir "$work/map"
continuity-concentrator init --store "$work/store"
continuity-concentrator project-add --store "$work/store" --project map --root "$work/map"
map_record() { continuity-concentrator "$@" --store "$work/store" --project map; }
map_record note --author 案内係 --label 橋 --text '橋を渡れる。' > "$work/first.json"
bridge=$(python3 -c 'import json,sys; print(json.load(sys.stdin)["data"]["record"]["entity_id"])' < "$work/first.json")
map_record read "$bridge" --revision 1 --body
```

`note` に必要な内容は本文だけ。`--author` を省くと `unspecified` になる。`--label` は既定で「メモ」、`--scope` は省略できる。`--text` の代わりに `--file -` で標準入力、`--file PATH` で UTF-8 ファイルを渡せる。JSON や命令文に見える文章も文字列のまま保存する。空白だけの入力と UTF-8 で 1 MiB を超える本文は受け付けない。

下書きの UUID は毎回異なる。検索や引継ぎで見る短い表示には作成時の冒頭240字までを使う。原文を確かめるときは `read --body` を使う。担当者が本文だけを更新したときも、作成時の表示はそのまま残る。

## 2. 原文とは別に解釈を記録する

製図係が実際に読んだ第1版を `derived_from` で指定する。考えの由来には `derived_from`、前提として必要な記録には `depends_on` を使える。どちらを選ぶかは記録する人が決める。

```sh
map_record capture --file - <<EOF
{
  "kind": "note", "label": "目印", "author": "製図係",
  "body": "橋を目印にできそうだ。",
  "record_surface": {
    "context": "散歩道の地図", "current_state": "橋を検討中",
    "action": "未定", "detail_refs": []
  },
  "relations": [{"type": "derived_from", "ref": "$bridge", "revision": 1}]
}
EOF
```

別の人に先行案を見せずに考えてもらうときは、`map_record read "$bridge" --revision 1 --body` で得た原文、識別子、版、行範囲を渡せる。`truncated` が真なら `next_line` の値を `--start-line` に指定して続きを読む。資料そのものを取り込んだ記録では `--body` の代わりに `--stored-source --evidence-index 0` で該当の保存原文を読む。通常の `bundle` は関連する記録や必須記録を含み得る。相手にも台帳全体へのアクセスがあれば、渡す情報を絞っても他の記録の閲覧は制限されない。

## 3. 訂正した記録を起点に辿る

```sh
map_record update "$bridge" --expect 1 --file - <<'EOF'
{"body":"橋は通行止め。","record_surface":{"context":"案内係の訂正","current_state":"橋は通行止め。"}}
EOF
map_record dependents "$bridge"
map_record read "$bridge" --revision 1 --body
```

- `root` は第2版の橋。`dependents` に製図係の「目印」が深さ1で現れる。
- `links` の `source` は使った側、`target` は使われた側。目印の参照版 `expected_revision` は1、橋の最新版 `current_revision` は2。従って `revision_state` は `changed`。版が同じなら `matched`、参照版を固定していなければ `unpinned` になる。
- `other_links` は見つかった記録に接する置換・衝突・参照候補。これらを経由して先まで辿ることはない。置換前の資料を使った記録が必要なら、その UUID からも調べる。
- 最後の `read` には第1版の「橋を渡れる。」がそのまま残る。

指定した案件の各記録の最新版だけを調べる。過去の版で使われ、その後外された関係は `history` と版を指定した `read` で調べる。記録のない使い道や他の案件まで網羅した結果は得られない。版の一致から、内容が今も妥当だとは判断できない。

指定しなければ到達できる全段を辿る。`--depth 1` で直接の参照元だけに絞ると、その先にも別の参照元があった箇所の UUID が `frontier` に残る。応答が収まらなければ `budget_too_small` を返す。`--max-bytes` を増やすか、深さを絞って参照元ごとに続ける。

## MCP で同じ操作を使う

`continuity_write` に次の引数を渡すと新しい下書きが一件できる。保存を伴うので、上の例をそのまま続けるときは省く。

```json
{"operation":"note","arguments":{"project_id":"map","text":"橋を渡れる。","author":"案内係","label":"橋"}}
```

`continuity_query` で参照元を調べる。下の `UUID` は保存結果の `data.record.entity_id` に置き換える。

```json
{"operation":"dependents","arguments":{"project_id":"map","ref":"UUID","depth":1}}
```

MCP は起動時に指定した台帳を使う。書込み用の `note` は本文を直接受け取り、ファイル名を指定する引数は持たない。
