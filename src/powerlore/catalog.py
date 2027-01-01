"""lookup and explain over the PLI catalog."""

from __future__ import annotations

import re

from .pli import PLI
from .protocol import Answer, Level, Status, answer

_TOKEN = re.compile(r"[A-Za-z0-9]+")
_BRIEF = ("name", "module", "kind")


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(text)]


def lookup(pli: PLI, query: str, limit: int = 10) -> Answer:
    q = _tokens(query)
    hits = []
    for e in pli.entries.values():
        if query.strip() == e["name"]:
            hits.append((1000, e))
            continue
        name_t = set(_tokens(e["name"]))
        text_t = set(_tokens(f"{e.get('module', '')} {e.get('type', '')}"))
        score = sum(3 for t in q if t in name_t) + sum(1 for t in q if t in text_t)
        if score:
            hits.append((score, e))
    hits.sort(key=lambda h: (-h[0], h[1]["name"]))
    found = [{k: e.get(k) for k in _BRIEF} for _, e in hits[:limit]]
    if not found:
        return answer(pli, Status.GAP, data={"query": query})
    return answer(pli, Status.ACCEPTED, Level.K, {"query": query, "entries": found})


def explain(pli: PLI, name: str) -> Answer:
    e = pli.entries.get(name)
    if e is None:
        return answer(pli, Status.GAP, data={"name": name})
    return answer(pli, Status.ACCEPTED, Level.K, dict(e))
