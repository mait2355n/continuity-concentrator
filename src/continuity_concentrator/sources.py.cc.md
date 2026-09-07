---
schema_version: continuity-code-note/v1
entity_id: c6976ee3-4d0d-42c7-a318-69ec9f88a5f9
source: sources.py
source_sha256: e1791d54ca37de5cf54afdc236e58e3f08e264906c9ebb55e18aff3f756af5cf
status: inferred
---

# 明示root内の原資料を安定して読む

## 役割

[sources.py](sources.py) は原資料を読取り、保存用snapshot・鮮度比較・全行単位の抜粋・明示patternによる探索を提供する。台帳に依存せず、原資料も変更しない。ファイル内容を推論で補わず、観測できたbytesと読めなかった理由を呼出側へ返す。

## 構成

|構成要素|受け持つこと|
|---|---|
|`_relative_path` / `_canonical_root`|相対POSIX pathと既存rootを検査・整形|
|`_source_fd`|rootから開いたディレクトリ記述子に子孫参照を結び、symlinkを辿らず通常ファイルを開く|
|`_current_bytes` / `_signature` / `_read_bounded`|サイズ制限付き読取と、前後・現行pathのstat比較による不安定な読取の拒否|
|`snapshot_source` / `check_evidence`|原文・hashの保存材料と、保存hashに対する現行状態|
|`read_excerpt` / `_with_size`|全行単位で切り、返却JSON自身のbyte数に収める抜粋|
|`discover_sources` / `_matches_pattern`|明示globと除外規則、選択結果・除外理由の列挙|

## 入出力

`snapshot_source(root, path)` はpath、sha256、size_bytes、observed_at、textを返す。`check_evidence` は登録されたpath/hashについてcurrent・changed・missing・unreadableを返し、保存根拠を書き換えない。

`read_excerpt` は保存根拠と開始行・行数・予算を受け、textと行範囲、truncated/next_line、期待・現行hashを返す。コードが変わっていたら既定では拒み、allow_changedを明示した場合だけchangedとして返す。`discover_sources` はpathsとexcludedを返す。探索対象は引数のpatternsで決まり、ディスク全体の探索には広げない。

## 守る条件

- 相対pathのみ。絶対path、`..`、NUL、backslash、上限を超える深さ・長さを拒む。原資料は厳格UTF-8・NULなし・通常ファイル・最大1MiB。
- root配下のsymlinkは内部を指すものも拒む。読取前後、pathで見た実体、rootから再度開いた実体を比較し、検出した入替はsource_unstableとする。
- 抜粋は最大500行。改行と末尾未改行を保ち、途中の一行を切って成功にしない。最初の一行すら入らない予算では失敗し、読み飛ばさない。
- 探索はhidden・依存物・生成物・cacheを枝刈りし、理由を返す。除外に一致した結果ゼロと、patternの物理的不一致を区別する。後者はsource_pattern_no_match。
- 最大1000ファイル、走査100000項目。探索の除外規則を、明示したsnapshotやreadへの一律拒否条件に読み替えない。

## 依存・関連

[records.py](records.py.cc.md)のJSON計量・時刻・例外を使う。[service.py](service.py.cc.md)は台帳の明示rootを渡し、操作応答全体の予算をさらに検査する。[source_changes.py](source_changes.py.cc.md)はこのsnapshotから保存原文との差分を作る。使い方は[原資料と詳細読取](../../docs/v1-usage.md)を参照する。

[code_notes.py](code_notes.py)は相対位置の検査、安定したbytesの取得、UTF-8復号、ディレクトリ記述子の補助を再利用する。コードと隣接文書の両方がこの原資料境界に従う。文書の新規公開はcode_notes側が担当する。

## 変更時の確認

symlink、ファイル・祖先の入替、読取中の伸長、巨大な一行、CRLF・CR・非ASCII・末尾未改行を確認する。抜粋を継いで元のbytesを再構成できるか、除外対象しかない探索を不一致と誤報しないかも見る。

非公開補助の変更でも、code-note-init/read/syncの観測・symlink拒否・新規公開へ及ぶため、通常の抜粋経路だけで確認を終えない。

## 未確認

個別ファイルの安定した観測を、複数ファイルが同一瞬間の状態だった証明にはできない。全ての競合やOS実装を網羅した防御、原資料の真実性、本文の人間受理は未確認。
