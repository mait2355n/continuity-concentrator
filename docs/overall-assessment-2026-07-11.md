# Continuity Concentrator 全体評価 — 2026-07-11

Status: 査定時点の観測記録。実装・設定・活性化状態は変更していない。最終人間受理は pending。

## 文書 profile

- `profile_schema_version`: `continuity-overall-assessment/v0`
- `repository_id`: `continuity-concentrator`
- `document_kind`: 人間が読む査定報告。CLI、MCP、API、機械出力の新規契約ではない
- `assessment_scope`: 思想、境界、Python 実装、CLI、MCP、版付き schema、example、skill、plugin draft、試験、配備、受理証拠
- `observed_at`: `2026-07-11T21:54:14+09:00`
- `write_boundary`: 本文書の新規作成のみ。既存制作物、Codex 設定、plugin/MCP 登録は不変更
- `contract_boundary`: 本文中の CLI/MCP/error/output 記述は査定対象の引用・分析であり、本報告自身の public I/O surface ではない
- `final_human_decision`: `pending`

## 浅い復帰面

- `context`: 現行 Continuity Concentrator 制作物を、印象点ではなく層別の証拠で査定した。
- `current_state`: 概念境界と repo-local 通常系は強い。一方、鮮度、対象参照、要求制約、書込完全性、包装可搬性には受理前の差戻し事項がある。
- `action`: 当面は repo-local の調査用試作に留め、P1 改良条件を満たすまで plugin 活性化・一般利用・人間受理を進めない。
- `detail_refs`: `README.md`、`docs/boundary.md`、`docs/mcp-continuity-bundle-contract.md`、`docs/prototype-acceptance.md`、`src/continuity_concentrator/bundle.py`、`src/continuity_concentrator/cli.py`、`tests/`

## 1. 総合判定

この制作物は、**概念実証として成立した、よく構造化された自己記述型 prototype** である。監査・管制・継続・人間受理の責務を分離し、不明や推論を隠さず、浅い復帰面から必要時だけ深読へ昇格する思想は強い。46 件の試験、版付き schema、MCP stdio smoke、plugin validator もあり、単なる構想ではない。

しかし、**「継続性を正しく保つ一般利用可能な system」としては未成立**である。最も重い理由は、形式上 valid なまま、古い現況・無関係な対象・無視された制約・衝突した生成物を成功として返せることにある。これは本作が防ごうとしている「綺麗な偽完全性」そのものだ。

単一完成度点へ潰すべきではない。層別判定は次の通り。

| 評価層 | 判定 | 要旨 |
| --- | --- | --- |
| 概念・責務境界 | 強い | 継続層を監査・管制・受理から分離できている |
| 情報模型・版付き契約 | 条件付きで強い | 形状・参照整合は強いが、意味的不変条件と鮮度保証が弱い |
| repo-local 通常実行 | 条件付き pass | 46 tests、CLI、MCP smoke、plugin validator は成功 |
| 継続内容の正確性 | 差戻し相当 | 現役の自己復帰面が既に現行 CLI と矛盾する |
| 対象選択・制約遵守 | 差戻し相当 | `target_refs`、`source_scope`、`include_*` が成功応答へ正しく反映されない |
| 書込・生成完全性 | 差戻し相当 | 衝突、黙示上書き、象徴連結逸脱、部分書込、裸例外がある |
| 包装・可搬性 | 未達 | wheel は build 成功するが必要資源を含まず、実行不能 |
| plugin / global MCP 活性化 | 未実施 | 現行 runtime には登録されていない |
| 実案件での有効性 | 未検証 | 回復精度、誤関連付け率、再開時間短縮の証拠がない |
| 人間受理 | pending | 査定補助は受理を代行しない |

Critical 級の任意命令実行、source example 自動削除、大域設定の無断変更は観測していない。ただし、形式的な保安監査や規格適合検査を行った、という意味ではない。

監査上の勧告は `request_revision`。活性化判断は `repo_local_only` または `defer` を維持するのが妥当で、最終判断は人間に残す。

## 2. 評価方法

### 2.1 証拠区分

- `observed`: 現行 file、line、command、再現 probe で直接確認した。
- `inferred`: 実装構造から合理的に導けるが、実運用では未再現。
- `unknown`: 今回の範囲で証拠がない。
- `pending_human_decision`: 人間の価値判断・権限判断を要する。

### 2.2 重大度と優先度

- High: 中核価値、権限、データ完全性、受理判断を誤らせ得る。
- Medium: prototype 内では封じ込められるが、公開・拡張・保守前に直すべき。
- Low: 品質・可読性・運用効率の改善。
- P1: 人間受理、plugin 活性化、一般利用より前の gate。
- P2: 次の公開候補または規模拡大より前。
- P3: P1/P2 後の整備。

現状が未活性化の repo-local prototype であるため P0 は付けていない。活性化・無人運用を先に行うなら、P1 の一部は即時阻害事項へ昇格する。

### 2.3 同一性の査定規則

`task.id`、`target_ref`、continuity artifact の `id`、表示 label、filesystem path、`bundle_ref` / `manifest_ref` を別のものとして扱った。path が存在すること、prefix が許可されること、task summary が一致することは、同じ実体を指す証明ではない。

## 3. 現行 inventory と実行証拠

`.venv` と `__pycache__` を除く現行構成は 86 files。主な行数は次の通り。

| 面 | 規模 |
| --- | ---: |
| Python 実装 | 985 lines |
| tests | 955 lines |
| Markdown docs | 3,297 lines |
| JSON Schemas | 1,254 lines、16 schema |
| examples | 1,173 lines、24 YAML + 1 JSON |

文書・schema・example が実装よりかなり厚い。設計先行の強みである一方、同じ `current_state` を複数面へ複写した結果、既に漂流が起きている。

主要な live evidence:

| 検査 | 結果 |
| --- | --- |
| `uv run --python 3.13 --extra test python -m unittest discover -s tests -v` | exit 0、latest rerun: `Ran 46 tests in 0.750s ... OK` |
| plugin validator | exit 0、`Plugin validation passed` |
| `continuity-concentrator names` | exit 0、`continuity-naming/v0` |
| `uv lock --check` | exit 0 |
| acceptance bundle validator | `valid=true` |
| `codex plugin list` | 対象 plugin なし |
| `codex mcp list --json` | 対象 MCP なし |
| Git | この workspace は Git repository ではない |
| wheel build | exit 0 だが docs/schemas/examples を含まず、bundle 呼出しは `FileNotFoundError` |

`valid=true` や 46 tests pass は、その検査範囲の構造・挙動を示す。内容鮮度、一般利用価値、人間受理の証明ではない。

代表検証 command:

```sh
uv run --python 3.13 --extra test python -m unittest discover -s tests -v
uv run --python 3.13 continuity-concentrator names
uv run --python 3.13 --with pyyaml python ${CODEX_HOME:-$HOME/.codex}/skills/.system/plugin-creator/scripts/validate_plugin.py plugins/continuity-concentrator
uv lock --check
codex plugin list
codex mcp list --json
```

再現 probe の入力、観測結果、判定対象は各 F-01〜F-10 に記した。probe は `mktemp` 相当の一時領域または process 内の synthetic data を使い、既存制作物を変更していない。

## 4. 強み

### S-01 — 責務境界が明晰

`README.md:3-9` と `docs/boundary.md:3-28` は、`semantic-guard` を監査、`resource-control-plane` を管制、Continuity Concentrator を継続材、人間を最終受理者として分ける。この境界は skill、activation、acceptance 文書でも概ね保たれている。

価値は、継続層へ優先度・承認・実行権限を盛っていないことにある。境界を崩さず他層へ材料を渡せる設計は、そのまま残すべきだ。

### S-02 — 不完全性を第一級の出力にしている

`missing`、`inferred`、`stale_candidates`、`debt`、pending decision を分け、`README.md:77` で「自信ある再構成より明示的不完全性」を優先する。この価値判断は妥当で、本作の独自性でもある。

### S-03 — 木と辺の責務分離がよい

Node の親子階層を復帰順に使い、Relation を依存・重複・衝突・失効波及へ使う。階層へすべての意味を押し込まないため、後の graph 拡張にも耐えやすい。

### S-04 — 浅い復帰面と深読昇格の考え方が実用的

`record_surface` と `read_elision` は、「毎回すべて読む」か「何も読まない」かの二択を避ける。`safe_without_detail_read`、`must_read_detail_when`、`active_escalation_refs` を分けた点は強い。

### S-05 — 非破壊既定と人間 gate が具体的

Folio 生成は明示出力先を要求し、既定で既存 file の上書きを拒否する。plugin install、global MCP 登録、generated artifact promotion、人間受理も暗黙実行しない。prototype の暴走範囲を小さく保っている。

### S-06 — 契約を executable evidence へ接続している

版付き schema、fixture、参照整合試験、直接 Python、CLI、MCP stdio、`--project` 起動、plugin validator まで繋がっている。46 tests は万能ではないが、通常系 prototype が実在する証拠としては強い。

### S-07 — 将来 export を正本へ昇格させていない

OKF は `docs/okf-export-profile.md:16-42` で export/read profile に留め、canonical continuity artifacts を置換しない。境界判断はよい。ただし、実装済み能力として数えてはならず、P1 より先に進める理由もない。

## 5. 問題点

### F-01 — 自己継続面が既に古い

- severity: High
- priority: P1
- state: observed

CLI は `src/continuity_concentrator/cli.py` と `docs/daily-development-use.md:15-39` に存在する。

一方、`status: active` の `examples/nodes/project.continuity-concentrator.yaml:11-17` と、現行 MCP response が返す `examples/manifests/add-continuity-bundle-tool.manifest.yaml:4-9` は「user-facing CLI は無い」と記す。`docs/prototype-brief-2026-06-25.md:47` と acceptance bundle も古い能力記述を残す。

さらに project node の `freshness.last_checked` は 2026-06-25 で、`stale_when` には README や prototype scope の変更が挙がる。README はその後 2026-06-30 に更新されたが、node は `active` のままだ。

`src/continuity_concentrator/bundle.py:594-624` の鮮度昇格は relation type、debt、pending activation だけを見る。`freshness.last_checked`、`stale_when`、source revision、hash、mtime は評価しない。

影響: 後続 agent が浅い復帰面を信じるほど、現行状態から離れる。本作の中核価値への直接反例である。

要改良:

1. current authority を一つ定め、snapshot / historical / normative / guide を区別する。
2. source revision、hash、mtime、明示版など、機械判定可能な freshness trigger を持つ。
3. trigger 発火後は `active` / `confirmed` のまま返さず、`stale` または `stale_candidate` へ降格する。
4. CLI 存否、公開 command、schema version など少数の高価値事実から横断不変条件試験を置く。

受理証拠: source 変更 fixture により関連 surface が stale へ移り、現行 CLI 能力に関する相互矛盾がゼロになる。

### F-02 — 対象参照と要求制約が成功応答へ反映されない

- severity: High
- priority: P1
- state: observed

`target_refs` は内部 entity ID、外部擬似 ID、document path を同じ文字列欄に入れる。`_is_known_or_declared_ref` は prefix または path existence で許可するが、実際の選択分岐は nodes、relations、views、debts しか処理しない。

再現では次がすべて `ok: true` となり、既存 task の bundle を返したが、`node_refs`、`relation_refs`、`view_refs` は空だった。

- `design.continuity-boundary`
- `docs/boundary.md`
- `artifact.unrelated-project`

`source_scope.include=[bundles, manifests]` で docs を許可しなくても、9 個の `docs/...` detail refs が返った。全 `include_*` を false にしても、参照先 bundle / manifest には inferred、stale candidates、debt が残った。`include_stale_candidates` は実装上ほぼ未使用である。

また、bundle は `task.id`、manifest は `task.summary` で別々に探索されるため、task identity と artifact pairing の authority が一致していない。

影響:

- 無関係な対象へ関連 material を返す偽成功。
- caller が許可していない source family の露出。
- `include_inferred=false` 等を安全境界として使えない。
- 将来 source adapter を増やした時、権限境界の破損へ直結する。

要改良:

1. entity ID、external ref、document path を型付き union として分ける。
2. `ref`、未解決候補、lineage、path を別欄にし、解決状態を返す。
3. target family ごとに resolver を置き、未対応 family は `unsupported_target_kind` で失敗する。
4. 成功条件へ「対象に結びつく consulted evidence が一件以上」を置く。
5. `source_scope` を index load 前の authority boundary として適用する。
6. `include_*` を response だけでなく参照先 artifact 内容まで一貫させる。
7. bundle と manifest を同一 task identity で結合する。

受理証拠: 外部・path・fragment・無関係 target の正負 fixture、全 family と全 flag の対照試験、許可外 source read ゼロ。

### F-03 — 生成面に衝突、黙示上書き、出力先逸脱、部分成功がある

- severity: High
- priority: P1
- state: observed

Folio Batch schema は target 間の `id` / `slug` 一意性を要求しない。同じ slug の二 target は検証を通り、`target_count=2` と同じ `folio_ref` 二本を返したが、実 file は一個だけだった。後者が前者を黙って上書きした。

MCP 生成側の `_slugify_task_id` は多対一で、`task/a` と `task-a` が同じ `task-a.bundle.yaml` / `task-a.manifest.yaml` へ写る。再現では二呼出しとも成功し、後者が前者を上書きした。

`create-folios` は `output/folios` が外部 directory への象徴連結でも成功し、選択出力 directory 外へ folio を書いた。複数 file は逐次書込で、途中失敗時の rollback もない。既存 generated bundle / manifest に対する no-overwrite、排他、原子的確定もない。

影響: provisional output であっても、成功 summary と実体数がずれ、別 task の継続材を失い得る。

要改良:

1. task ID、folio ID、slug の一意・長さ・正規化規則を固定する。
2. 生成 path の衝突を既定拒否し、上書きは別の明示権限へ分ける。
3. resolve 後 path が output root 配下か確認し、象徴連結逸脱を拒否する。
4. temporary staging へ全件書込・検証後、原子的に確定する。
5. failure injection、同時 writer、再実行、cleanup の試験を置く。

受理証拠: 重複、slug 衝突、長大 ID、symbolic link、途中失敗、並行 writer が構造化失敗し、失敗後の残留 file がゼロ。

### F-04 — read-only 表示と実際の副作用が矛盾する

- severity: High
- priority: P1
- state: observed

`README.md:67-74`、`docs/mcp-continuity-bundle-contract.md:3`、`src/continuity_concentrator/mcp_server.py:13-16` は MCP tool を read-only と説明する。一方、`output.artifact_mode=generate_missing` は `var/generated/continuity/` へ書く。plugin manifest は `Write` capability を持つため、面ごとの説明も揃っていない。

正確な効果分類は「`existing_only` は非書込、`generate_missing` は限定書込」である。

影響: agent や利用者が read-only authority として許可した tool から filesystem mutation が起きる。

要改良:

- 読取 tool と生成 tool を分離する、または tool 名・説明・機械注釈・input schema で副作用を明示する。
- 「source example を変えない」と「filesystem へ書かない」を別の性質として記す。

受理証拠: tool discovery だけで副作用、書込場所、既定、権限を判別でき、読取呼出し前後の filesystem が不変。

### F-05 — 版付き失敗包絡と停止性に穴がある

- severity: High
- priority: P1
- state: observed

不正 schema 入力や未知 target は構造化 error になる。だが、壊れた batch YAML は CLI で JSON error ではなく traceback を stderr へ出した。MCP の example index 読込も主な try block の外にあり、壊れた YAML や resource 欠落が裸例外になる。長大 task ID の filesystem error も安定 code へ写像されない。

親 node が `node.a -> node.b -> node.a` の循環を持つ synthetic probe は 500ms で終わらず timeout した。現行試験は parent existence を見るが、非循環性を検査しない。

影響: 自動呼出し元が failure を判別できず、局所 data 欠陥で MCP worker が停止しない。

要改良:

- YAML、JSON、schema、path、resource、collision、cycle、write、internal consistency の error catalog を置く。
- graph traversal に visited set と cycle error を入れる。
- 全公開経路が版付き failure envelope または MCP error contract へ収束するよう試験する。

受理証拠: malformed YAML、missing resource、cycle、long ID、permission failure が有限時間内に安定 code を返す。

### F-06 — schema は形状に強いが意味的不変条件に弱い

- severity: High
- priority: P1
- state: observed

activation 文書は、`commands_executed=true` を実行後だけに許し、human path selection と command evidence を要求する。しかし schema は `decision_status`、`selected_path`、`commands_executed`、`pending_decision` を独立検査する。

次の矛盾 record は schema error 0 件だった。

- `decision_status=executed`
- `selected_path=null`
- `commands_executed=false`
- `pending_decision=true`
- `acquired_at=not-a-timestamp`

日時は多くの schema で非空文字列に過ぎず、ISO 8601 を強制しない。`inferred` 配列も汎用 status enum を使うため、現行 manifest には `inferred` 内の `status: confirmed` が存在する。

影響: validator pass が、決定整合・鮮度・推論分離の証拠に見えてしまう。

要改良:

- conditional schema で状態相関を固定する。
- `format: date-time` と runtime `FormatChecker` を使い、timezone 方針を決める。
- artifact 種別ごとの狭い status enum に分ける。
- field-level invariant と否定 fixture を追加する。

受理証拠: 矛盾 activation、無効 timestamp、`inferred + confirmed` が不合格になり、現行正例は移行後 schema に適合する。

### F-07 — build / validator の成功が可搬性の成功ではない

- severity: High for distribution、Medium for current repo-local use
- priority: P1 if activating or distributing、otherwise P2
- state: observed

wheel build は exit 0 だったが、成果物は Python 4 files と dist-info のみで、`docs/schemas` と `examples` を含まない。展開 wheel から bundle を呼ぶと `continuity-bundle-request-v0.schema.json` が見つからず `FileNotFoundError` になった。

plugin `.mcp.json` は `/absolute/path/to/continuity-concentrator` の絶対 path に固定される。移設 copy でも plugin validator は旧 path のまま pass できるため、「移設先 package を検証したつもりで旧 checkout を起動する」偽成功が起こり得る。

これは `docs/mcp-deployment.md:47-54` の source-tree-only 境界内では既知の制約だが、plugin の一般的な説明や build surface と衝突する。

要改良:

- repo-local source tree 専用を製品境界として固定し build/distribution surface を外す、または
- package data と `importlib.resources` 等で resource を同梱し、runtime source root を明示注入する。
- plugin path を相対化または install 時解決し、validator 後に実 MCP startup probe を行う。
- Python package `0.0.0` と plugin `0.1.0` の版対応規則を置く。

受理証拠: source checkout の無い清浄環境で wheel / installed plugin から CLI と MCP が動く。または非対応 surface が明示的に存在しない。

### F-08 — 受理証拠は構造的に valid だが内容が古い

- severity: Medium
- priority: P2。ただし人間受理直前は P1
- state: observed

`docs/prototype-acceptance.md:188-200` と acceptance bundle は `Ran 39 tests` を latest evidence とするが、現行は 46 tests。acceptance bundle の command evidence には `acquired_at` が無く、`valid=true` の shape validation は陳腐化を検出しなかった。

後から追加された `names`、`create-folios`、Atlas/Folio、書込 mode、今回の負系、wheel failure も現行 acceptance criteria と residual risk へ十分反映されていない。

影響: 「受理資料がある」ことが「受理資料が現行である」ことへすり替わる。

要改良:

- command、exit、version、acquired_at、source revision、environment を自動採取する。
- evidence TTL または stale condition を持つ。
- acceptance criteria を現行 public surfaces と主要負系へ再接続する。
- validator は shape と freshness を別々に報告する。

受理証拠: 全 criterion が現行 timestamp 付き evidence へ辿れ、古い test count や source revision を機械的に stale と判定する。

### F-09 — Read Elision が task-local になり切っていない

- severity: Medium
- priority: P2
- state: observed

`DEFAULT_DETAIL_REFS` は activation decision を常に含み、`_active_escalation_refs` はそれを常に active escalation にする。そのため、単純な project node 選択でも `read_elision.status=partial` となり、`supported` 分岐が現行既定ではほぼ到達不能である。

加えて default detail refs は多数の repository-wide docs を毎回返す。これは task-scoped concentration より「固定索引」に近い。

影響: 深読省略の利益を弱め、無関係な activation debt が全 task へ波及する。

要改良:

- pending decision と task / selected refs の関連性を解決してから昇格する。
- default refs を最小化し、必要な relation closure から detail refs を導く。
- `supported`、`partial`、`not_supported` の到達可能な fixture を置く。

受理証拠: activation 非依存 task では `supported` が返り、関連 debt がある時だけ `partial` へ移る。

### F-10 — 試験は通常系に強いが、製品価値と運用は未検証

- severity: Medium
- priority: P2
- state: observed / unknown

46 tests のうち相当数は文書断片、schema shape、参照存在、pending marker を検査する。今回の target false-success、flag 不履行、cycle、duplicate slug、symbolic link、partial write、wheel resource 欠落、意味的陳腐化は通過後に発見された。

また、次は unknown である。

- 実案件での回復精度、誤関連付け率、欠落率
- 作業再開時間や再読量の削減
- 大規模 graph、同時 writer、負荷、memory 使用
- 他 OS、network filesystem、電源断・disk full
- threat model、依存脆弱性、供給網
- 長期運用での stale 検知率

要改良:

- invariant / property / mutation / failure-injection tests を追加する。
- 小規模 fixture pass と実案件 validation を分ける。
- 過去案件 pilot で「正しい復帰」「誤復帰」「未解決露出」「再開時間」を記録する。

受理証拠: 代表実案件で誤関連付けと stale 漏れが許容範囲内にあり、従来手順より再開費用が下がる。

## 6. 原因分析

主要問題は独立していない。四つの設計傾向から派生している。

1. **静的 artifact を先に作り、鮮度閉路を後回しにした。**  
   `freshness` と `stale_when` は存在するが、source change から status へ戻す closed loop がない。

2. **自己 repo の小さな example corpus を、source adapter の代用にした。**  
   prototype としては速いが、task-scoped / general project という表現が実能力より先に広がった。

3. **形状検証を意味検証へ過大拡張した。**  
   `additionalProperties: false` や version const は強いが、identity、相関、鮮度、因果は別の invariant を要する。

4. **現況を複数文書へ複写し、supersession を実行系にしなかった。**  
   新しい daily guide が古い前提を supersede しても、MCP が返す node / manifest / acceptance surface は更新されない。

このため false-success の共通形は次になる。

`shape valid -> command pass -> semantic mismatch remains -> acceptance material still looks complete`

## 7. 改良順序

### Phase A — P1: 受理・活性化前の gate

1. **鮮度と正本を修復する**
   - current authority と historical snapshot を分ける。
   - source revision に基づく stale 判定を入れる。
   - 現行 node、manifest、bundle、acceptance evidence を再査定する。

2. **参照・範囲・制約契約を修復する**
   - typed target ref と解決状態。
   - `source_scope` を authority boundary にする。
   - `include_*` の完全な対照試験。
   - task / bundle / manifest identity の統一。

3. **書込面を分離して完全性を守る**
   - read tool と write tool の分離または明示 annotation。
   - 一意性、no-overwrite、path containment、symbolic link、atomic commit、rollback。

4. **停止性と failure contract を固定する**
   - cycle 検出。
   - 全 error の版付き code 化。
   - timeout / failure injection。

5. **決定・鮮度 schema の意味的不変条件を固定する**
   - activation state correlation。
   - datetime format。
   - artifact 固有 status。
   - 否定 fixture。

Phase A 完了条件: F-01〜F-06 の再現 probe がすべて期待どおり失敗または安全成功し、現行通常試験も通る。

### Phase B — P2: 包装・受理・運用品質

1. wheel / plugin / source-tree-only の製品境界を選ぶ。
2. portable resource loading と実起動 validator を置く。
3. acceptance evidence を自動採取し、stale を検出する。
4. Read Elision を task-local にする。
5. Python 版、OS、同時実行、負荷、部分失敗を検査する。
6. 実案件 pilot を行う。

Phase B 完了条件: clean environment の end-to-end と、実案件の有効性 evidence が揃う。

### Phase C — P3: 整理と将来拡張

1. 文書台帳へ normative / guide / snapshot / decision / historical、`supersedes`、`reviewed_at` を記す。
2. 重複した repository profile と current-state prose を参照へ寄せる。
3. schema annotation と共通 status 語彙を整える。
4. Git / CI / release / version 対応を整える。
5. OKF export は Phase A/B 後に再評価する。

## 8. 強みと問題の対応

| 強み | 反転して現れた問題 | 守るべき改良原則 |
| --- | --- | --- |
| 明示的不完全性 | 無関係 target でも成功し、空選択を関連ありと推論 | 証拠ゼロは成功にしない |
| 版付き schema | 矛盾 state と無効時刻を valid にする | shape と semantic invariant を分ける |
| Read Elision | 固定 activation ref で常時 partial | task-local relevance を先に解く |
| 非破壊既定 | write-capable MCP が read-only と表示 | source non-mutation と filesystem read-only を分ける |
| 人間 gate | acceptance evidence 自体が stale | gate の evidence に鮮度を持たせる |
| repo-local 安全境界 | plugin 説明だけ一般 project へ広い | 宣伝範囲を実 source boundary に合わせる |

## 9. 未決定の管制表

`review_at` は実装日程が未選択のため、捏造した日時ではなく event trigger で記す。append-only ledger へ昇格する場合は、実時刻を ISO 8601 で補う。

| subject | owner | needed_for | blocking_status | evidence | next_action | review_at | resolution_condition |
| --- | --- | --- | --- | --- | --- | --- | --- |
| self-hosted 専用か一般 project 用か | human / maintainer | plugin scope、source adapter | blocking | F-02、F-07、`plugin.json`、`.mcp.json` | 製品範囲を選ぶ | plugin 活性化または multi-repo 能力主張の前 | skill、plugin、MCP、source boundary が同じ範囲を示す |
| current-state の正本 | maintainer、最終確認は human | stale 判定、handoff | blocking | F-01、F-08 | authoritative surface と snapshot を分類 | 次の Phase A 計画を確定する前 | 同じ現況 claim の current authority が一つ |
| activation path | human | runtime mutation | blocking | `docs/activation-decision.md`、plugin/MCP absent の live 観測 | `repo_local_only` / install / global MCP / defer を選ぶ | runtime-changing command の前 | 人間 decision record と command evidence |
| final prototype acceptance | human | accepted status | blocking | F-01〜F-10、`docs/prototype-acceptance.md` | 本査定と改訂 evidence を review | Phase A/B の完了証拠が揃った時 | accept / request_revision / defer の明示判断 |
| OKF 実装時期 | human / maintainer | 将来 export | not_blocking | `docs/okf-export-profile.md:3-42` | P1/P2 後に再評価 | Phase B の再評価後 | core continuity correctness が先に満たされる |

## 10. 受理再検討条件

少なくとも次が揃うまで、`accepted` や「一般利用可能」を主張しない。

1. 現行復帰面の CLI 存否矛盾が解消され、stale trigger が機械的に働く。
2. 無関係 target、未対応 ref、許可外 source、false の `include_*` が正しく拒否または除外される。
3. duplicate ID/slug、slug collision、symbolic link、partial write、cycle、malformed YAML が構造化 failure になる。
4. tool discovery が read/write 効果を正確に示す。
5. activation schema が矛盾状態と不正 timestamp を拒否する。
6. clean environment の包装方針が pass するか、source-tree-only が明確に非配布契約となる。
7. acceptance evidence が現行 command、timestamp、source revision、主要残危険を含む。
8. 最終人間判断が記録される。

## 11. 調査限界

- 既存制作物の修正、plugin install、global MCP 登録、runtime restart、公開は行っていない。
- 外部 OKF 仕様本文の妥当性や準拠性は検査していない。
- 形式的な保安審査、依存脆弱性 database 照合、license/SBOM/署名検査は行っていない。
- 性能は小規模 fixture のみで、規模・並行性の結論を出していない。
- 実案件 pilot と人間受理は未実施。
- Git 履歴がないため、意味変更の正確な時系列は file 内容と mtime 以上には確定できない。

## 12. 文書監査と完了証拠

- `semantic-guard doctor`: pass。9 checks pass、calibration fixtures 51/51 pass。
- `understand_target`: pass。評価対象、目的、非目的、未知、検証経路を確認。
- `audit_plan`: warn。実際には WP1〜WP5 と委譲契約があるため、work-package detector の未認識は generic warning と判断。
- `audit_conventions`: warn。査定対象として引用した CLI/MCP を、本報告自身の public I/O と誤分類した output/error/stream 警告は category mismatch として不採用。
- `audit_decision_state`: warn。実質的だった `review_at` と evidence 不足は第9節へ採用。対象仕様から引用した `inferred`、`pending` 等の語彙検出は自動的な未決定 record にしない。
- `finish_check`: pass、score 1.0。文書、実行証拠、非変更境界、残危険、未実施検査が揃った。
- in-memory acceptance bundle: `acceptance-review-bundle/v1` として strict validation pass。`final_human_decision.status` は `pending`。追加 file は作成していない。

監査 pass は制作物の正しさや受理を意味せず、warn も自動的な差戻し命令ではない。採否理由を上記の通り明示した。

## 13. 最終判断境界

本査定は次を勧告する。

- 現時点の扱い: `request_revision`
- runtime: `repo_local_only` または `defer`
- 次の作業: Phase A の P1 gate
- final_human_decision: `pending`

これは自動的な棄却でも受理でもない。概念と通常系 prototype の価値は十分にある。ただし、核心である「正しい継続」を守る閉路が未完成のまま、包装や export を先へ進めるのは順序が逆だ。
