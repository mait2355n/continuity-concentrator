# Continuity Concentrator

書きかけの一文も、相談の経緯も、判断に使った資料も、後からその続きを考えられるように残す。CLI と MCP から手元の SQLite 台帳を使う。相談の例を試すだけなら台帳は要らない。外部の言語モデルへの接続は不要。

## インストールして一例を試す

Git と [uv](https://docs.astral.sh/uv/) がある環境では、次の3行で試せる。Python 3.11 以上に対応し、以下では 3.13 を使う。

```sh
uv tool install --python 3.13 git+https://github.com/mait2355n/continuity-concentrator.git
continuity-concentrator --version
continuity-concentrator demo
```

`demo` は同梱の[地図の打合せ](examples/consultation.json)を読む。作業中のファイルや台帳には触れない。地図の目印として、二人が同じ「橋」を提案したあと、片方だけが撤回した。さらに別の人が「水門」を「水車」に訂正している。

| 返る案 | 発案者 | どこを見ればよいか |
| --- | --- | --- |
| 橋 | 編集者 | `data.successor` の「比較中の案」に残る。撤回したのは案内係の橋だけ |
| 水車 | 製図係 | 同じく「比較中の案」。訂正後の発言を指し、引用者に発案者が変わることはない |
| 井戸 | 未確認 | `data` の「以前の案・現状未確認」に残る |

自分の相談で使うには、[発言記録の作り方](docs/consultation.md)に沿って発言者や訂正先を指定する。会話を自動で収集したり、誰の案かを文面から推測したりはしない。

```sh
continuity-concentrator resume-consultation --project demo --topic map --file examples/consultation.json
```

この例のファイルはリポジトリのルートにある。自分で用意した JSON を標準入力から渡す場合は `--file -` を使う。MCP からは `continuity_query` の `resume_consultation` を呼び出せる。

## 走り書きを残す

文章がまだ案とも呼べない段階で、`note` にそのまま渡せる。次の例では一時ディレクトリだけを使う。台帳の場所は毎回 `--store` で指定する。

```sh
work=$(mktemp -d)
mkdir "$work/map"
continuity-concentrator init --store "$work/store"
continuity-concentrator project-add --store "$work/store" --project map --root "$work/map"
continuity-concentrator note --store "$work/store" --project map --text '記憶が地形になるのかもしれない。'
continuity-concentrator search --store "$work/store" --project map --query 地形
```

`note` は一回ごとに新しい下書きを作る。作者や用途を推定せず、原文を本文に残す。`search` の `data.results` にある UUID を使うと、`read` でその版の本文を読める。

あとで解釈を加える場合は、別の記録に参照先と版を残せる。原文を訂正したときは `dependents` が、その原文を参照していた記録を辿る。[原文と解釈を分けて、訂正後に参照元を確かめる例](docs/notes-and-uses.md)を用意した。

実際の作業では一時ディレクトリを使わず、[保存先と対象プロジェクト](docs/v1-usage.md)を指定する。台帳には根拠の原文も残るため、保存してよい資料に範囲を絞る。

## 目的から探す

| やりたいこと | 手引き |
| --- | --- |
| メモを残す、初版だけを渡す、訂正した資料の使い道を調べる | [走り書きと参照元](docs/notes-and-uses.md) |
| 発言の訂正や撤回を追い、未決の相談に戻る | [相談の再開](docs/consultation.md) |
| 保存、検索、原文の部分読取、判断の訂正 | [CLI と MCP の使い方](docs/v1-usage.md) |
| コードの隣に説明を置き、確認した版を台帳へ写す | [隣接文書](docs/code-notes.md)・[実例](src/continuity_concentrator/paths.py.cc.md) |
| 保存時と現時点の根拠の差を見て、必要な欄だけ直す | [理解記録の選択と訂正](docs/code-maintenance.md) |
| Codex から使う | [プラグインの導入と更新](docs/plugin-package.md) |
| 退避・復元、移設、旧資料の移行 | [移行手順](docs/v1-migration.md) |
| 作業を引き継いでコードを直す | [改修の引継ぎ](docs/code-modification-handoff.md) |
| 入出力や検証範囲を確かめる | [公開契約](docs/v1-contract.md)・[検証範囲](docs/v1-verification.md)・[開発手順](CONTRIBUTING.md) |

## 更新する場合

`0.2.0` では `continuity-concentrator --version` と `continuity-concentrator-mcp --version` の両方で版が分かる。以前の `0.1.0` には機能の異なる配布物がある。台帳の形式は v1 のまま。設定済みの MCP は更新後に再接続する。

```sh
uv tool install --reinstall --python 3.13 git+https://github.com/mait2355n/continuity-concentrator.git
```

uv を使わない場合は、Python の仮想環境を有効にして `python -m pip install git+https://github.com/mait2355n/continuity-concentrator.git` で導入できる。

## 判断の範囲

検索は字句と登録済みの関係を使う。登録されていない依存関係や、記録同士の意味上の矛盾をすべて発見できるわけではない。`current` は記録した根拠や依存先の確認結果であり、記述の真偽や本人の承認を示さない。

開発用の[回帰試験](https://github.com/mait2355n/repository-tests/tree/main/continuity-concentrator)は別管理。通常の導入には不要。

旧 v0 の `names`、`create-folios`、`resolve-refs` と旧 MCP 操作は例示資料を使う。[旧版の局所利用](docs/repo-local-usage.md)・[旧MCP資料](docs/mcp-deployment.md)・[起動方式の検討](docs/activation-decision.md)・[試作時の受入](docs/prototype-acceptance.md)・[整合性](docs/coherence-policy.md)・[読込省略](docs/read-elision.md)に当時の経緯を残している。
