# 開発と改修

変更するファイルが分かる場合は、その隣の `.py.cc.md` を読む。役割・構成・条件・関連から原コードと試験へ進み、変更後には説明と確認済みコードのhashも整える。説明のhash一致は意味の正しさを自動検証しない。

## 開発環境

Python 3.11以上とuvを使う。新しいcloneのルートで次を実行する。

```sh
uv sync --locked --extra test --python 3.13
uv run --locked python -m unittest discover -s tests -v
uv run --locked python scripts/verify_publication.py
```

新規依存や公開操作の変更では、`pyproject.toml`、`uv.lock`、schema、CLI/MCPの接続、[公開契約](docs/v1-contract.md)と利用手順を合わせる。通常の改修で実利用者の台帳を使わず、一時資料と一時台帳で確認する。

## 構成

- `records.py`、`register.py`: 記録の契約、SQLite、不変な履歴と版比較。
- `sources.py`、`source_changes.py`: 明示root内の資料観測と変更の照合。
- `service.py`: v1共通操作、候補選択、復帰用の束、結果包と予算。
- `code_notes.py`: コードの隣の説明と明示同期。
- `cli.py`、`v1_cli.py`、`mcp_server.py`: 公開入口。
- `migration.py`: 旧資料をv1へ明示取込する。
- `bundle.py`、`reference_resolver.py`: v0互換経路。v1台帳とは区別する。

## 配布前

```sh
uv run --locked python scripts/verify_distribution.py --python 3.13
```

配布したファイルが開発環境なしで動くかは、単体試験とは別に確認する。[検証範囲](docs/v1-verification.md)に実際の公開経路と失敗例を示す。戻す変更や未検証事項がある場合は、試験件数だけで隠さず変更説明に記す。

技能は `skills/continuity-concentrator/SKILL.md` が正本。`plugins/continuity-concentrator/skills/continuity-concentrator/SKILL.md` と一致させる。パッケージ、プラグイン、稼働中のMCPは別に版と起動先を確かめる。

公開時点ではライセンスを設定していない。利用許諾の条件は所有者 `mait2355n` が定める。
