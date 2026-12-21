"""Select optional reading aids. No model, decision replay, register or network access."""
from __future__ import annotations

import re
import unicodedata

from . import vocabulary
from .records import ContinuityError


# A case is a lens for reading, never a verdict. Each pattern column must
# match in the same passage. Prefer narrower contrasts to single terms.
_DECISION = r"(?<!新卒)(?<!中途)(?<!人材)採用(?!面接|試験|担当|活動|枠|人数|情報|ページ|候補|通知|内定)|採否|承認|決定|判断|採る|却下"
_CANCEL = r"撤回|取り消|取消|取り下げ|取りやめ|白紙に戻"
_EDITION = r"初版|旧版|新版|改訂|改版|第?\d+版|別の版|版違い"
_COUNT = r"各[巻室人冊箱回自々]|[一1]つずつ|ごとに|当たり"
_RULES = (
    ("quoted", "voice speaker decision", r"引用|伝聞|又聞き|発言を写|言葉を借", _DECISION + r"|命令|指示|誰の発言|発言者"),
    ("dual", "issue withdrawal matter", _CANCEL, r"番号|指示先|対象", r"ずれ|違|一致しな|曖昧|使用済み"),
    ("oppose", "withdrawal reject history", _CANCEL, r"不採用|却下|棄却"),
    ("correct", "correction hold decision", r"訂正|改め|変更|修正", r"保留"),
    ("withdraw", "withdrawal decision history", _CANCEL, _DECISION + r"|提案|案を|発言"),
    ("unread", "coverage gap history", _DECISION, r"未読|続き|その後|以降|末尾|後続", r"不明|未読|未確認|わから|分から|読[まめん]|確かめられな"),
    ("wording", "matter target decision", r"文面|文章|書面|議事録|文言|原稿", r"承認|合意|許可|賛成|同意|(?:よい|いい|問題ない)と言", r"だけ|のみ|範囲|実行|増刷|公開|印刷"),
    ("adopt-term", "definition target verdict", r"定義|用語|呼び名", _EDITION, _DECISION),
    ("authorship", "provenance originator formulator", r"発案|提案|案を(?:誰が)?出|考えた|考案|考え、", r"明文化|書[いき]|文にし|記述|記録者|まとめ|文章化|文章を整|文面を整"),
    ("neighbors", "reading question candidate", r"隣(?:は|って|が|も)[^。\n]{0,60}[?？]|(?:隣|それ|あれ|これ|どれ|前の案|指示語|代名詞)[^。\n]{0,32}(?:指す|指し|どれ|何の|曖昧|不明|わから|分から)|指示先が(?:不明|曖昧)"),
    ("occurrence", "passage source reference", r"原文|同じ(?:語|文|表現|文字)|引用|出現|同じ単語|先頭", r"位置|箇所|何番目|二度目|後ろ|[二2]回目|範囲|どこ"),
    ("copy", "derived identity target", r"原画|原本|元の(?:図|作品|文)|原稿", r"複製|写し|コピー|派生"),
    ("alias", "identity label reference", r"名称|呼び名|名前|識別子|図番|同名", r"同一|別物|別人|同じもの|別名|別の名前|異なる|違う|と呼ぶ"),
    ("short", "definition bound concept", r"字数|文字数|短編|[万千百\d]字", r"未満|以下|以上|含む|ちょうど"),
    ("elsewhere", "context purpose audience", _EDITION + r"|別の用途|別用途|別の読者", r"流用|適用|使[えう]|引き継|効力|採否|有効"),
    ("revision", "edition version entity", _EDITION, r"違い|変更|変え|比較|比べ|同じ|差分|どの版"),
    ("timing", "recorded query frame", r"記録(?:時|日)|記録した|後から届|後日判明", r"適用|時点|当時|その時|分かっていた"),
    ("hours", "window query scope", r"有効|適用期間|期限", r"まで|から|期間|いつ|時点|現在"),
    ("specific", "request specification design", r"要求|依頼|要望", r"仕様|設計|実装案"),
    ("two", "alternatives proposal originator", r"複数|二つ|両方|別々|どちら|比べ|比較|[AB甲乙]案|本人が.{1,40}AIが", r"提案|候補|[AB甲乙]案|案を|案の|案が|案と"),
    ("norm", "duty ban norm", r"必須|義務|必要はない|必ずしも", r"禁止|いけない|不要|ではな|でな|任意"),
    ("proposal", "permission preference duty", r"許容|許可|よい|構わない|してもいい", r"推奨|勧め|すべき|ほうが|望ましい"),
    ("both", "condition both either", r"かつ|両方|どちらも", r"または|又は|もしくは|いずれか|どちらか"),
    ("deadline", "exclusive conflict attribute", r"締切|締め切り|期限", r"食い違|矛盾|二つ|違う|[0-9]+時.{0,24}[0-9]+時"),
    ("propagate", "dependency expand premise", r"依存|前提|根拠|上流|参照元|配布には", r"影響|変更|訂正|波及|食い違|再確認|後続"),
    ("local", "gap dependency finding", r"資料|根拠|参照先", r"未読|続き|未確認|未入手"),
    ("conflict", "conflict sign witness", r"矛盾|食い違|相反|不一致|あるという.{0,30}ないという", r"記録|報告|検査|点検|同じ|資料|結果"),
    ("exception", "exception condition negation", r"例外|臨時休", r"条件|情報がない|未確認|適用|除く"),
    ("need", "necessary sufficient", r"必要条件|十分条件|表面.{0,20}確認.{0,20}裏面.{0,12}未確認"),
    ("reason", "premise consequence argument", r"前提|仮定|なら", r"帰結|結論|推論|導け|導く|成り立つ"),
    ("assumed", "hypothesis observation report", r"仮説|仮定|推測", r"観測|報告|実測|事実|根拠|検証|伝聞|確認済"),
    ("blank", "measured missing total", r"未測定|測っていない|測定していない|未計測|欠測", r"ゼロ|零|0|合計"),
    ("lamp", "each total measured", _COUNT, r"合計|総数|全体で", r"灯|照明"),
    ("count", "each total quantity", _COUNT, r"合計|総数|全部で|全体で"),
    ("quantifier", "negation all some", r"全部|全て|すべて|全員|全室|いずれも|各室", r"ではな|わけでは|一部|一つも|少なくとも|空室.{0,20}使用中"),
    ("seconds", "bound threshold quantity", r"[0-9一二三四五六七八九十百千万]|ちょうど|境界", r"以内|未満|以上|以下|を超え"),
    ("part", "part grant action", r"一部|部分|全体|一箇所", r"許可|承認|権限"),
    ("print", "grant action criterion", r"印刷|公開|実行|配布|投稿|送信|発注", r"許可|権限|承認|してよい|してもいい|許し|認め"),
    ("handover", "feeds input output", r"前の作業|前工程|後工程|作業間|次の作業", r"成果物|引き継|渡す|入力|出力"),
    ("inspect", "inspection result criterion", r"検査|検証|点検|試験", r"未実施|未実行|未確認|していない|不明|判定でき|結果|確かめられな|検査なし"),
)

# Additional contrasts need not imply a specific example or disposition.
_CONTRASTS = (
    ("preference duty", "勧めと義務の区別", r"推奨|勧め|望ましい|とよい|ほうがいい", r"義務|必須|強制|任意"),
    ("result coverage gap", "結果を確認した範囲", r"試し|検査|試験|検証|実験", r"結果|報告", r"未読|まだ見|まだ読|見ていな|読んでいな"),
    ("hold reject", "保留と棄却の区別", r"保留", r"不採用|棄却|却下"),
    ("proposal decision", "提案と決定の区別", r"提案|試案", r"決定|承認|採否|採用"),
    ("correction decision", "判断の訂正", r"訂正|修正", r"判断|決定|採否|採用"),
    ("voice speaker", "引用と本人の表明の区別", r"引用(?:しただけ|にすぎない|に過ぎない|なのか)"),
    ("speaker voice", "発言と引用の区別", r"引用|要約", r"発言|誰が|誰の|出所"),
    ("originator provenance", "発案者の特定", r"提案|案を|発案", r"誰の|誰が|だれが|発案者"),
    ("source basis", "根拠として使った資料", r"出典|原資料|原文", r"裏付け|根拠|参照"),
    ("decision target history", "記録された採否の対象と経緯", r"案[がのをに]|方針|提案|初稿|仕様|企画", _DECISION),
    ("missing gap witness", "裏付けに足りない資料", r"根拠|証拠|裏付け", r"不足|欠落|足り|見当たら|見つから|がな[いく]"),
    ("role provenance", "誰の発言をどう解釈したか", r"発言|原文", r"解釈|読み違|誤読|言い換え"),
    ("reading reference", "指示先を特定できない表現", r"何を指す|どれを指す|誰を指す|どの案のこと|参照先が不明|(?:前|後|先|その案|そっち)(?:って|とは)(?:どれ|どの|どっち)"),
)
_SHORT_TERMS = {"撤回", "訂正", "保留", "仮説", "前提", "矛盾", "許容", "推奨", "来歴"}

# The vocabulary supplies definitions. Keep case matches more specific than general clues.
_PATTERNS = tuple((case, keys.split(), tuple(re.compile(p) for p in tests))
                  for case, keys, *tests in _RULES)


def check_rules(entries: dict, cases: dict) -> None:
    """An upstream change to a case must not silently redirect a reading aid."""
    for keys, *_ in _CONTRASTS:
        if not set(keys.split()) <= entries.keys():
            raise ContinuityError("vocabulary_unavailable", "Review the pinned terms and selection rules.")
    if not {"coverage", "alternatives", "originator", "question", "dependency", "conflict"} <= entries.keys():
        raise ContinuityError("vocabulary_unavailable", "Review the handoff vocabulary.")
    for name, keys, _ in _PATTERNS:
        if name not in cases or not set(keys) <= set(cases[name]["terms"]):
            raise ContinuityError("vocabulary_unavailable", "Review the pinned examples and selection rules.")


def _passages(text: str):
    # No pattern is allowed to combine words in unrelated fields or distant paragraphs.
    for line in text.splitlines():
        for start in range(0, len(line), 320):
            yield unicodedata.normalize("NFKC", line[start:start + 400])


def _readings(text: str, entries: dict, cases: dict):
    for passage in _passages(text):
        for case, keys, tests in _PATTERNS:
            if all(test.search(passage) for test in tests):
                for key in keys:
                    yield key, f"制作例『{cases[case]['title']}』に近い表現", case
                break
        else:
            for keys, reason, *patterns in _CONTRASTS:
                if all(re.search(pattern, passage) for pattern in patterns):
                    for key in keys.split():
                        yield key, reason, None
                    break
            # Short common words such as 案 and 版 would match 案内 and 版画.
            for key, row in entries.items():
                if (len(row["term"]) >= 3 or row["term"] in _SHORT_TERMS) and row["term"] in passage:
                    yield key, "語彙集の用語との一致", None


def _select(texts=(), *, signals=(), fallback=(), term=None, limit=3) -> dict:
    source, entries, cases = vocabulary.load()
    check_rules(entries, cases)
    items = []
    seen = set()

    def add(key, field, reason, case=None):
        if key in seen or len(items) >= limit:
            return
        seen.add(key)
        row = entries[key]
        item = {k: row[k] for k in ("key", "term", "meaning", "example", "limit")}
        item.update(field=field, reason=reason)
        if case is not None:
            item["case"] = case
        items.append(item)

    if term is not None:
        match = next((k for k, row in entries.items() if term in (k, row["term"])), None)
        if match is None:
            raise ContinuityError("unknown_term", "Use an exact vocabulary key or Japanese term.")
        add(match, "term", "指定された用語")
    for signal in signals:
        add(*signal)
    for field, text in texts:
        if len(items) >= limit:
            break
        for key, reason, case in _readings(text, entries, cases):
            add(key, field, reason, case)
            if len(items) >= limit:
                break
    for signal in fallback:
        add(*signal)
    return {"advisory_only": True, "source": source, "items": items}


def guide(*, text: str | None = None, term: str | None = None, limit: int = 3) -> dict:
    if type(limit) is not int or not 1 <= limit <= 5 or (text is None) == (term is None):
        raise ContinuityError("invalid_argument", "Supply text or term, and a limit from 1 to 5.")
    value = text if text is not None else term
    if not isinstance(value, str) or not value.strip() or len(value) > 65536 or not is_utf8(value):
        raise ContinuityError("invalid_argument", "Use 1 to 65536 nonblank UTF-8 characters.")
    return _select([("text", text)] if text is not None else (), term=term, limit=limit)


def is_utf8(value: str) -> bool:
    try:
        value.encode("utf-8")
        return True
    except UnicodeEncodeError:
        return False


def for_bundle(data: dict, query: str) -> dict:
    # Only the selected surfaces may contribute. Avoid issuing extra register
    # reads or mining omitted records, hidden bodies, evidence, or past revisions.
    def texts():
        yield "task", data["task"]
        yield "query", query
        for i, record in enumerate(data["records"]):
            if record["freshness"]["status"] == "stale":
                continue
            for field in ("current_state", "context"):
                yield f"records/{i}/record_surface/{field}", record["record_surface"][field]
            yield f"records/{i}/label", record["label"]

    signals = []
    if data["manifest"]["conflicts"]:
        signals.append(("conflict", "manifest/conflicts", "記録に衝突や置換の食い違いがある"))
    if any(r["freshness"]["dependency_changes"] for r in data["records"]):
        signals.append(("dependency", "records", "依存先の版や置換先に確認が必要"))
    return _select(texts(), signals=signals)


def for_consultation(result: dict) -> dict:
    current = result["successor"]
    if not current:
        return _select(signals=[("coverage", "evidence/tail_verified", "発言記録の末尾が未確認")])
    options = current["比較中の案"]
    signals = []
    if len(options) > 1:
        signals.append(("alternatives", "successor/比較中の案", "複数の案が比較中"))
    mentions = {e["id"] for e in result["evidence"]["events"] if e["act"] == "mention"}
    if any(item["発言"] in mentions for item in options):
        signals.append(("originator", "successor/比較中の案", "発案者が未確認の案がある"))
    fields = [("successor/未決の問い", current["未決の問い"]), ("successor/目的", current["目的"])]
    fields.extend((f"successor/比較中の案/{i}/案", item["案"]) for i, item in enumerate(options))
    return _select(fields, signals=signals, fallback=[
        ("question", "successor/未決の問い", "相談の末尾に未決の問いがある")])
