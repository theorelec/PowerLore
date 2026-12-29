"""lookup and explain over the PLI catalog."""

from __future__ import annotations

import re

from .pli import PLI
from .protocol import Answer, Level, Status

_TOKEN = re.compile(r"[A-Za-z0-9]+")
_BRIEF = ("id", "module", "kind", "class")


def _tokens(text: str) -> list[str]:
    return [t.lower() for t in _TOKEN.findall(text)]


def lookup(pli: PLI, query: str, limit: int = 10) -> Answer:
    q = _tokens(query)
    hits = []
    for e in pli.entries.values():
        ident = e["id"].lower()
        if query.strip().lower() == ident:
            hits.append((1000, e))
            continue
        id_t = set(_tokens(e["id"]))
        text_t = set(_tokens(" ".join(str(e.get(k, "")) for k in ("statement", "scope"))))
        score = sum(3 for t in q if t in id_t) + sum(1 for t in q if t in text_t)
        if score:
            hits.append((score, e))
    hits.sort(key=lambda h: (-h[0], h[1]["id"]))
    found = [{k: e.get(k) for k in _BRIEF} for _, e in hits[:limit]]
    status = Status.ACCEPTED if found else Status.GAP
    return Answer(status, Level.K if found else None, pli.version, pli.manifest_hash,
                  {"query": query, "entries": found})


def explain(pli: PLI, ident: str) -> Answer:
    target = pli.resolve(ident)
    e = pli.entries.get(target)
    if e is None:
        return Answer(Status.GAP, None, pli.version, pli.manifest_hash, {"id": ident})
    data = dict(e)
    if target != ident:
        data["alias_of"] = ident
    return Answer(Status.ACCEPTED, Level.K, pli.version, pli.manifest_hash, data)
