# 開発と改修

変更するファイルが分かる場合は、その隣の `.py.cc.md` を読む。役割・構成・条件・関連から原コードと試験へ進み、変更後には説明と確認済みコードのhashも整える。説明のhash一致は意味の正しさを自動検証しない。

## 開発環境と回帰試験

macOS または Linux で Git、Python 3.11 以上と uv を用意し、本体のルートで実行する。動作確認だけなら最初の2行で足りる。

```sh
uv sync --locked --python 3.13
uv run --locked continuity-concentrator demo
```

回帰試験は [repository-tests](https://github.com/mait2355n/repository-tests/tree/main/continuity-concentrator) で管理する。以下は本体の HEAD に対応する試験を新しい一時ディレクトリに取得する。初回にはネットワーク接続が要る。

```sh
suite_dir=$(mktemp -d)
suite_ref=$(git show HEAD:.github/workflows/ci.yml | sed -n 's/^ *suite_ref: "\([a-f0-9]*\)"$/\1/p')
git clone --no-checkout https://github.com/mait2355n/repository-tests.git "$suite_dir"
git -C "$suite_dir" checkout --detach "$suite_ref"
python3 "$suite_dir/continuity-concentrator/run.py" "$PWD" --python 3.13 --distribution
```

この実行はコミット済みの本体と試験を一時領域に展開する。作業中の変更を検査する場合は作業ブランチにコミットしてから実行する。試験の更新が必要なら、試験側の作業ブランチで候補をコミットし、先に `--candidate` で組合せを試す。試験側を確定した後、本体の `.github/workflows/ci.yml` にある再利用ワークフローと `suite_ref` の両方を同じ40桁のコミット ID に更新し、通常の検証をやり直す。

新規依存や公開操作を変更するときは、`pyproject.toml`、`uv.lock`、該当するスキーマ、CLI と MCP、[公開契約](docs/v1-contract.md)と利用手順を合わせる。実利用者の台帳を使わず、一時資料と一時台帳で確認する。

## 構成

- `records.py`、`register.py`: 記録の契約、SQLite、不変な履歴と版比較。
- `sources.py`、`source_changes.py`: 明示root内の資料観測と変更の照合。
- `dependents.py` は記録された依存と派生を参照元へ辿る。
- `service.py`: v1共通操作、候補選択、復帰用の束、結果包と予算。
- `code_notes.py`: コードの隣の説明と明示同期。
- `cli.py`、`v1_cli.py`、`mcp_server.py`: 公開入口。
- `migration.py`: 旧資料をv1へ明示取込する。
- `bundle.py`、`reference_resolver.py`: v0互換経路。v1台帳とは区別する。

## 共通語彙の参照版を確かめる

[Work Vocabulary](https://github.com/mait2355n/work-vocabulary) のチェックアウトを隣に置き、CC のルートから実行する。ローカルに対象のコミットがあれば通信は要らない。作業中の未コミットの変更は取り込まない。

```sh
python3 -IB tools/work_vocabulary.py ../work-vocabulary
```

更新するときは次の順で確認する。

1. 共通語彙側で語義と制作例を確認し、使うコミットを決める。
2. 上のコマンドに `--update <40桁のコミットID>` を付ける。指定した Git オブジェクトから二つの JSON ファイルを取得し、キー、例と語の対応を確認する。ロックは最後に更新する。中断した場合は前の版を復元するか、選んだ版を再度取り込む。
3. `docs/work-vocabulary/` の差分、語の選び方、案内・出所の記述を見直す。試験側の `.github/workflows/continuity-concentrator.yml` で語彙の取得先も同じコミットに固定する。試験と本体の組合せを確かめてから公開する。

通常の利用者はこの手順を実行する必要がない。

## 配布前

配布したファイルが開発環境なしで動くかは、単体試験とは別に確認する。[検証範囲](docs/v1-verification.md)に実際の公開経路と失敗例を示す。戻す変更や未検証事項がある場合は、試験件数だけで隠さず変更説明に記す。

技能は `skills/continuity-concentrator/SKILL.md` が正本。`plugins/continuity-concentrator/skills/continuity-concentrator/SKILL.md` と一致させる。パッケージ、プラグイン、稼働中のMCPは別に版と起動先を確かめる。

公開時点ではライセンスを設定していない。利用許諾の条件は所有者 `mait2355n` が定める。
