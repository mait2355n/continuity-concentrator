---
schema_version: continuity-code-note/v1
entity_id: a0d24af5-c2a6-4511-8f3f-22bc1d3b3a31
source: __init__.py
source_sha256: 750fc58ecd66da42378e4d42bf651cb8c1e83e9e35bdc910e3e27a5da5cd6419
status: inferred
---

# パッケージの版表示

## 役割

[__init__.py](__init__.py) はPythonパッケージの版を公開する小さな入口。台帳の初期化、保存先の選択、CLIやMCPの起動は行わない。単にパッケージをimportしただけで利用環境を変更しないため、処理の入口とは分けてある。

## 構成

`__version__` は現在 `0.1.0`。`__all__` は `__version__` だけを列挙する。関数・型・他モジュールへのimportはない。

## 入出力

`from continuity_concentrator import __version__` で版文字列を得る。操作の要求や復帰記録は受け取らず、標準出力・ファイル・台帳へは書かない。

## 守る条件

- パッケージ版と `continuity-record/v1` などのデータ形式の版を混同しない。
- 版表示のためのimportに、台帳作成やネットワーク接続を持ち込まない。

## 依存・関連

実際のコマンド入口は[cli.py](cli.py.cc.md)、MCP入口は[mcp_server.py](mcp_server.py.cc.md)。公開データの版は[公開契約](../../docs/v1-contract.md)と[記録の正規化](records.py.cc.md)を参照する。

## 変更時の確認

パッケージ版を変えるときは、[包装設定](../../pyproject.toml)のversionと配布物内の表示を照合する。データ形式の変更は、それぞれのschemaと移行条件を別途確認する。

## 未確認

この本文は版定数とimport構成からの説明。配布先に現在どの版が導入されているかは、このファイルだけでは分からない。人間による説明の受理は未確認。
