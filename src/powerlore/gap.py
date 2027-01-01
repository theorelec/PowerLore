"""GAP: turn an uncovered question into a PowerLib issue link. Nothing is sent."""

from __future__ import annotations

from urllib.parse import urlencode

ISSUES = "https://github.com/theorelec/powerlib/issues/new"


def issue_url(question: str, context: str = "", release: str = "", manifest: str = "") -> str:
    body = "\n".join(
        line for line in (
            "### Question", question, "",
            "### Context", context or "-", "",
            f"PowerLib {release} · PLI manifest {manifest}" if release else "",
        )
    ).strip()
    title = "GAP: " + question.strip().splitlines()[0][:80]
    return ISSUES + "?" + urlencode({"title": title, "body": body, "labels": "gap"})
