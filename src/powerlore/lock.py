"""powerlib.lock: the PowerLib release PowerLore is pinned to."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Lock:
    repository: str
    release: str
    pli: str
    manifest_sha256: str


def read(path: str | Path) -> Lock | None:
    p = Path(path)
    if not p.is_file():
        return None
    data = tomllib.loads(p.read_text(encoding="utf-8")).get("powerlib", {})
    return Lock(
        repository=data.get("repository", ""),
        release=data.get("release", ""),
        pli=data.get("pli", ""),
        manifest_sha256=data.get("manifest_sha256", ""),
    )
