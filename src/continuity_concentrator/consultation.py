"""Prepare an open question from supplied statements, without consulting a store."""
from __future__ import annotations

import json
import re

from .records import ContinuityError, PROJECT_PATTERN


_HEADER = {"project_id", "topic_id", "source", "through", "owner", "tail_verified", "events"}
_ACT_FIELDS = {
    "propose": {"idea", "label"}, "mention": {"idea", "label"},
    "correct": {"idea", "target", "label"}, "quote": {"idea", "target", "label"},
    "withdraw": {"idea", "target"}, "adopt": {"idea", "target"}, "reject": {"idea", "target"},
    "ask": {"purpose", "question", "compare", "previous"},
}


def _require(ok: bool, message: str, position: int | None = None) -> None:
    if not ok:
        detail = {} if position is None else {"event_number": position}
        raise ContinuityError("invalid_consultation", message, detail,
                              "Check the source and event references before resuming.")


def _unique(pairs: list[tuple]) -> dict:
    result = dict(pairs)
    _require(len(result) == len(pairs), "Duplicate JSON key.")
    return result


def _text(value: object, *, prose: bool = False) -> bool:
    if not isinstance(value, str) or not 0 < len(value) <= 16000 or value != value.strip():
        return False
    # Python classifies the Japanese ideographic space as non-printable.
    return value.isprintable() or (prose and all(c == "\u3000" or c.isprintable() for c in value))


def _event(event: dict, number: int) -> None:
    _require(isinstance(event, dict) and isinstance(event.get("act"), str)
             and event["act"] in _ACT_FIELDS, "Unknown or absent act.", number)
    act = event["act"]
    fields = {"id", "act", "scope", "by"} | _ACT_FIELDS[act]
    _require(set(event) == fields, "Unexpected or missing event fields.", number)
    for field in fields - {"compare", "previous"}:
        if field == "by" and act == "mention" and event[field] is None:
            continue
        _require(_text(event[field], prose=field in {"label", "purpose", "question"}),
                 f"Invalid {field}.", number)


def resume_consultation(text: str, project_id: str, topic_id: str) -> dict:
    """Replay explicit references in order. Text equality never identifies an idea."""
    try:
        document = json.loads(text, object_pairs_hook=_unique)
    except ContinuityError:
        raise
    except (ValueError, RecursionError) as exc:
        raise ContinuityError("invalid_consultation", "Expected a single JSON object.") from exc
    _require(isinstance(document, dict) and set(document) == _HEADER
             and all(_text(document[k]) for k in _HEADER - {"events", "tail_verified"})
             and type(document["tail_verified"]) is bool, "Invalid consultation header.")
    _require(re.fullmatch(PROJECT_PATTERN, document["project_id"])
             and (document["project_id"], document["topic_id"]) == (project_id, topic_id),
             "Project or topic does not match the requested consultation.")
    events, owner = document["events"], document["owner"]
    _require(isinstance(events, list) and 1 <= len(events) <= 200, "Expected 1 to 200 events.")
    seen, decided = set(), set()
    origins, live = {}, {}
    for number, event in enumerate(events, 1):
        _event(event, number)
        eid, act, who, scope = event["id"], event["act"], event["by"], event["scope"]
        _require(eid not in seen and scope not in decided, "Repeated event or closed question.", number)
        seen.add(eid)
        _require((act == "ask") == (number == len(events)), "End with one open question.", number)
        if act == "ask":
            _require(who == owner and eid == document["through"], "Check question owner and endpoint.", number)
            break

        idea = event["idea"]
        if act in {"propose", "mention"}:
            _require(idea not in origins, "Reused idea ID.", number)
            origins[idea] = event
            live[idea] = event
            continue

        prior = live.get(idea)
        _require(prior and prior["scope"] == scope and prior["id"] == event["target"],
                 "Target must be the latest statement for this idea and question.", number)
        origin = origins[idea]
        if act == "quote":
            _require(event["label"] == prior["label"], "Quotation differs from its target.", number)
            continue
        _require(origin["act"] == "propose", "A mention has no identified proposer.", number)
        if act in {"correct", "withdraw"}:
            _require(who == origin["by"], "Only the proposer may change this idea.", number)
        else:
            _require(who == owner, "Only the owner may adopt or reject a proposal.", number)
        if act == "correct":
            live[idea] = event
        else:
            del live[idea]
            if act == "adopt":
                decided.add(scope)

    ask = events[-1]
    for key in ("compare", "previous"):
        refs = ask[key]
        _require(isinstance(refs, list) and len(refs) <= len(events) and all(map(_text, refs)),
                 f"Invalid {key} references.", len(events))
    selected = ask["compare"] + ask["previous"]
    options = {e["id"]: e for e in live.values() if e["scope"] == ask["scope"]}
    _require(len(set(selected)) == len(selected) and set(selected) <= options.keys(),
             "Repeated, closed, stale, or unknown option in question.", len(events))

    def display(ref: str) -> dict:
        item = options[ref]
        origin = origins[item["idea"]]
        return {"案": item["label"], "発案者": origin["by"] if origin["act"] == "propose" else "未確認",
                "発言": ref}

    successor = {}
    previous = selected
    if document["tail_verified"]:
        successor = {"目的": ask["purpose"], "未決の問い": ask["question"],
                     "比較中の案": [display(ref) for ref in ask["compare"]]}
        previous = ask["previous"]
    evidence = {key: value for key, value in document.items() if key != "events"}
    evidence["events"] = events[:-1] + [{key: ask[key] for key in ("id", "by", "scope", "act")}]
    return {"successor": successor, "以前の案・現状未確認": [display(ref) for ref in previous],
            "evidence": evidence}


def consultation_response(arguments: dict) -> dict:
    """Shared preview transport. Never open a path from the supplied data."""
    from .records import canonical_json, json_bytes
    from .service import DEFAULT_BUDGET, MAX_BUDGET, envelope, integer

    operation = "resume_consultation"
    try:
        required = {"project_id", "topic_id", "document"}
        if not required <= arguments.keys() <= required | {"max_bytes", "guide"}:
            raise ContinuityError("invalid_argument", "Supply project_id, topic_id, document and optional max_bytes or guide.")
        if type(arguments.get("guide", False)) is not bool:
            raise ContinuityError("invalid_argument", "guide must be boolean.")
        limit = integer(arguments.get("max_bytes", DEFAULT_BUDGET), "max_bytes", 512, MAX_BUDGET)
        document = arguments["document"]
        if not isinstance(document, (str, dict)):
            raise ContinuityError("invalid_argument", "document must be a JSON object or JSON text.")
        text = document if isinstance(document, str) else canonical_json(document)
        _require(len(text.encode("utf-8")) <= 16 * 1024 * 1024, "Input exceeds 16 MiB.")
        result = resume_consultation(text, arguments["project_id"], arguments["topic_id"])
        if arguments.get("guide"):
            from .guidance import for_consultation
            result["guidance"] = for_consultation(result)
        response = envelope(operation, result)
        size = json_bytes(response)
        if size > limit:
            raise ContinuityError("budget_too_small", "Consultation exceeds max_bytes.",
                                  {"required_bytes": size, "max_bytes": limit}, "Increase max_bytes.")
        return response
    except ContinuityError as exc:
        return envelope(operation, error={"code": exc.code, "message": str(exc),
                                          "detail": exc.detail, "hint": exc.hint})
    except (TypeError, ValueError, RecursionError):
        return envelope(operation, error={"code": "invalid_consultation", "message": "Expected UTF-8 JSON.",
                                          "detail": {}, "hint": "Check the supplied document."})
