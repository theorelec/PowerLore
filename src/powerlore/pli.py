"""Load and verify a PowerLib Interface (PLI) directory."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

SUPPORTED = ("1.",)


class PLIError(Exception):
    pass


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


class PLI:
    def __init__(self, root: str | Path):
        self.root = Path(root).resolve()
        manifest = self.root / "pli.json"
        if not manifest.is_file():
            raise PLIError(f"no pli.json in {self.root}")
        self.manifest_hash = sha256(manifest)
        self.manifest: dict[str, Any] = json.loads(manifest.read_text(encoding="utf-8"))
        self.version = str(self.manifest.get("pli", ""))
        if not self.version.startswith(SUPPORTED):
            raise PLIError(f"unsupported PLI version {self.version!r}")
        self.files: dict[str, str] = dict(self.manifest.get("files", {}))
        self._entries: dict[str, dict[str, Any]] | None = None
        self._families: dict[str, dict[str, Any]] | None = None
        self._aliases: dict[str, str] | None = None

    def path(self, rel: str) -> Path:
        p = (self.root / rel).resolve()
        if self.root not in p.parents:
            raise PLIError(f"path outside PLI: {rel}")
        return p

    def checked(self, rel: str) -> Path:
        """Return a file of the PLI after checking it against the manifest."""
        expected = self.files.get(rel)
        if expected is None:
            raise PLIError(f"not in manifest: {rel}")
        p = self.path(rel)
        if not p.is_file():
            raise PLIError(f"missing: {rel}")
        if sha256(p) != expected:
            raise PLIError(f"hash mismatch: {rel}")
        return p

    def verify(self) -> list[str]:
        problems = []
        for rel in sorted(self.files):
            try:
                self.checked(rel)
            except PLIError as e:
                problems.append(str(e))
        return problems

    def _json(self, rel: str) -> Any:
        return json.loads(self.checked(rel).read_text(encoding="utf-8"))

    @property
    def entries(self) -> dict[str, dict[str, Any]]:
        if self._entries is None:
            self._entries = {}
            for rel in sorted(self.files):
                if rel.startswith("catalog/") and rel.endswith(".json"):
                    for e in self._json(rel).get("entries", []):
                        self._entries[e["id"]] = e
        return self._entries

    @property
    def families(self) -> dict[str, dict[str, Any]]:
        if self._families is None:
            data = self._json("families.json") if "families.json" in self.files else {}
            self._families = {f["id"]: f for f in data.get("families", [])}
        return self._families

    @property
    def aliases(self) -> dict[str, str]:
        if self._aliases is None:
            data = self._json("aliases.json") if "aliases.json" in self.files else {}
            self._aliases = dict(data.get("aliases", {}))
        return self._aliases

    def resolve(self, ident: str) -> str:
        seen = set()
        while ident in self.aliases and ident not in seen:
            seen.add(ident)
            ident = self.aliases[ident]
        return ident
