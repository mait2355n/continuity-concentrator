"""Reverse lookup of explicitly declared, project-local uses in one snapshot."""
from __future__ import annotations

from collections import defaultdict, deque


def registered_uses(records: list[dict], root: str, depth: int | None) -> dict:
    """Keep every edge between reached records, including cycles and shared uses."""
    index = {row["entity_id"]: row for row in records}
    incoming: dict[str, list[str]] = defaultdict(list)
    for source, record in index.items():
        for rel in record["relations"]:
            if rel["type"] in {"depends_on", "derived_from"}:
                incoming[rel["ref"]].append(source)

    distance = {root: 0}
    queue = deque([root])
    frontier = []
    while queue:
        target = queue.popleft()
        if distance[target] == depth:
            # All records within the requested distance have been discovered.
            if any(source not in distance for source in incoming[target]):
                frontier.append(target)
            continue
        for source in incoming[target]:
            if source not in distance:
                distance[source] = distance[target] + 1
                queue.append(source)

    def describe(ref: str) -> dict:
        item = index[ref]
        return {"ref": ref, "revision": item["revision"], "label": item["label"],
                "author": item["author"], "status": item["status"],
                "kind": item["kind"], "depth": distance[ref]}

    links, other = [], []
    for source, record in index.items():
        for rel in record["relations"]:
            target = rel["ref"]
            if target not in index:
                continue
            if rel["type"] in {"depends_on", "derived_from"}:
                if source not in distance or target not in distance:
                    continue
                group = links
            elif source in distance or target in distance:
                group = other
            else:
                continue
            expected, current = rel["revision"], index[target]["revision"]
            state = "unpinned" if expected is None else ("matched" if expected == current else "changed")
            group.append({"source": source, "target": target, "type": rel["type"],
                          "expected_revision": expected, "current_revision": current,
                          "revision_state": state})

    return {
        "project_id": index[root]["project_id"], "root": describe(root),
        "dependents": [describe(ref) for ref in distance if ref != root],
        "links": links, "other_links": other, "frontier": frontier,
        "coverage": "Latest project records only. Follows declared depends_on and derived_from. "
                    "A matching revision does not verify content or rule out other uses.",
    }
