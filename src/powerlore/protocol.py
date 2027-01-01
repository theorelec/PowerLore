"""Answer vocabulary shared by the CLI and the MCP server."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from enum import Enum
from typing import Any


class Level(str, Enum):
    K = "K"  # kernel-checked
    C = "C"  # compiled checker, kernel-checked connection theorem
    N = "N"  # numerical or untrusted
    L = "L"  # language-model text


class Status(str, Enum):
    ACCEPTED = "ACCEPTED"
    NOT_ESTABLISHED = "NOT_ESTABLISHED"
    UNPROVED = "UNPROVED"
    REFUTED = "REFUTED"
    REJECTED = "REJECTED"
    GAP = "GAP"


@dataclass
class Answer:
    status: Status
    level: Level | None
    release: str
    pli: str
    manifest: str
    data: dict[str, Any] = field(default_factory=dict)
    diagnostics: list[dict[str, Any]] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        out = asdict(self)
        out["status"] = self.status.value
        out["level"] = self.level.value if self.level else None
        return out


def answer(pli: Any, status: Status, level: Level | None = None, data: dict | None = None,
           diagnostics: list | None = None) -> Answer:
    """An answer stamped with the PowerLib release and PLI it came from (RULES 7)."""
    return Answer(status, level, pli.release, pli.version, pli.manifest_hash,
                  data or {}, diagnostics or [])
