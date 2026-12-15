# Continuity Concentrator

長期作業の仕様、判断理由、根拠、未解決点を残し、次の担当が作業を再開するためのローカル継続支援系。人間やエージェントが書いた理解を、コードの隣のMarkdownと、版付きのSQLite台帳で引き継ぐ。

CLIとMCPで保存・検索・束化・根拠差分・訂正を行う。説明を読み、実際に改修し、次の担当へ訂正を戻せることを目指す。

同じ案件で案を比較している途中なら、[未決の相談の引継ぎ](docs/consultation.md)を使える。CLI の `resume-consultation` は指定した発言記録から目的、未決の問い、誰のどの案を比べているかを取り出す。台帳は使わない。

## コードの隣から読む

[`src/continuity_concentrator/`](src/continuity_concentrator/) の各Pythonモジュールには `名前.py.cc.md` がある。役割、構成、入出力、守る条件、依存・関連、変更時の確認、未確認の七節を持つ。相対リンクで繋がり、GitHub上でも読める。

- [同梱資料の位置を決める](src/continuity_concentrator/paths.py.cc.md): 小さな部品の例
- [操作を繋ぐサービス](src/continuity_concentrator/service.py.cc.md): 保存・検索・束化の全体
- [隣接文書の作成・読取・同期](src/continuity_concentrator/code_notes.py.cc.md): 文書と台帳の対応

付属文書が編集元で、台帳は版付きの写し。`code-note-init` は雛形作成、`code-note-read` は説明と一致状態の読取、`code-note-sync` は取得版と両ハッシュを条件にした同期を行う。自動の書戻しはない。

## 導入

Python 3.11以上とGitが必要。現在の検証対象はmacOS。以下はPOSIXシェルで、取得したリポジトリのルートから実行する。

```sh
git clone https://github.com/mait2355n/continuity-concentrator.git
cd continuity-concentrator
python3 -m venv .venv
. .venv/bin/activate
python -m pip install .
continuity-concentrator --help
```

外部のモデルAPIやアカウントは実行に不要。MCP設定は[利用手順](docs/v1-usage.md)、Codex連携は[プラグイン手順](docs/plugin-package.md)へ。

## 最小の一巡

同じシェル・リポジトリのルートで続ける。[paths.pyの説明](src/continuity_concentrator/paths.py.cc.md)を読み、一時台帳へ保存して検索・束化する例。台帳の保存先は `CONTINUITY_STORE` 又は各操作の `--store` で明示する。

```sh
cc_demo=$(mktemp -d)
export CONTINUITY_STORE="$cc_demo/store"
continuity-concentrator init
continuity-concentrator project-add --project demo --root "$PWD"
continuity-concentrator code-note-read --project demo \
  --path src/continuity_concentrator/paths.py > "$cc_demo/note.json"

python - "$cc_demo/note.json" <<'PY'
import json, subprocess, sys
from pathlib import Path

result = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
if not result["ok"]:
    raise SystemExit(result["error"])
note = result["data"]
print(note["markdown"], flush=True)
subprocess.run([
    "continuity-concentrator", "code-note-sync", "--project", "demo",
    "--path", note["path"],
    "--expect", str(note["record_revision"] or 0),
    "--expected-note-sha256", note["note_sha256"],
    "--expected-source-sha256", note["source_sha256"],
], check=True)
PY

continuity-concentrator search --project demo --query '資料' --view index
continuity-concentrator bundle --project demo \
  --task '同梱資料の位置を調べる作業を再開する' --query '資料'
```

応答はJSON。`ok` は操作の成否、束の `data.records` は復帰情報、`data.manifest` は不足・未解決・省略・失効候補を示す。コードと付属文書は変更しない。

訂正後は再読した改版とハッシュを渡す。コード変更時は意味も確認して文書の `source_sha256` を更新する。古い確認値、観測後の変化、版競合はそれぞれ拒む。詳しくは[隣接説明の使い方](docs/code-notes.md)へ。

## 記録と文書

台帳はUUIDで記録を識別し、全改版と根拠の原文を残す。束には浅い説明、契約、不確実性、選択理由、鮮度を載せ、長い本文や原文は必要時に読む。

|次に行うこと|文書|
|---|---|
|原資料取込、検索、束、詳細読取、訂正、MCP|[v1利用手順](docs/v1-usage.md)|
|付属文書の著述、同期、名前変更・移動|[コードの隣に理解を置く](docs/code-notes.md)|
|候補索引、根拠差分、部分更新|[理解記録の選択と訂正](docs/code-maintenance.md)|
|入出力・状態・予算の契約|[公開契約](docs/v1-contract.md)|
|退避・復元、移設、旧資料からの移行|[移行手順](docs/v1-migration.md)|
|実改修と次の担当への引継ぎ|[改修の引継ぎ](docs/code-modification-handoff.md)|

`names`、`create-folios`、`resolve-refs` と旧MCP工具は、例示資料を使うv0互換経路。v1台帳には `search` / `bundle` / `resolve` を使う。[旧MCP資料](docs/mcp-deployment.md)と[起動方式の検討](docs/activation-decision.md)は歴史資料として分けてある。

旧v0の関連資料: [局所利用](docs/repo-local-usage.md)、[整合性](docs/coherence-policy.md)、[読込省略](docs/read-elision.md)、[試作時の受入](docs/prototype-acceptance.md)。

## 検証と限界

開発用の検証にはuvを使い、リポジトリのルートでPythonと依存を先に揃える。

```sh
uv sync --locked --extra test --python 3.13
uv run --locked python -m unittest discover -s tests -v
uv run --locked python scripts/verify_publication.py
```

試験はCLI/MCP、改版競合、履歴・復元、原資料の境界、予算、隣接説明の読取・同期と拒否条件を扱う。配布物の隔離導入は [`verify_distribution.py`](scripts/verify_distribution.py) が検査する。前提と確認範囲は[検証文書](docs/v1-verification.md)を参照する。

検索は字句照合。未登録の依存、自然文の未知の矛盾、外部世界の変化は自動検出しない。ハッシュ一致はバイトの一致で、意味の正しさを証明しない。`draft` / `inferred` / `confirmed` は著者の宣言であり、人間の受理とは別。`ingest` も原文と文字通りの抜粋をdraftとして保存する。

別OS・複数ホストでの運用、人間や別モデルが改修を継続できる効果、長期の作成・維持費を含めた時間や費用の削減は、一般化して保証していない。試験成功や説明文書の存在を、その代わりの証拠にしない。

作者: mait2355n。ライセンスは未設定。
