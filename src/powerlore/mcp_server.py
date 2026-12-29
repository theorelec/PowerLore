"""MCP server over stdio. Requires the `mcp` extra."""

from __future__ import annotations

from typing import Any

from . import catalog, gap
from .check import check as run_check
from .pli import PLI


def serve(pli: PLI) -> None:
    try:
        from mcp.server.mcpserver import MCPServer as Server  # mcp 2.x
    except ImportError:
        from mcp.server.fastmcp import FastMCP as Server  # mcp 1.x

    app = Server("powerlore")

    @app.tool()
    def lookup(query: str, limit: int = 10) -> dict[str, Any]:
        """Find PowerLib results by name, statement or scope."""
        return catalog.lookup(pli, query, limit).to_dict()

    @app.tool()
    def explain(id: str) -> dict[str, Any]:
        """Statement, classification, scope, source and axioms of one PowerLib result."""
        return catalog.explain(pli, id).to_dict()

    @app.tool()
    def families() -> dict[str, Any]:
        """Families, their properties, submission fields and model boundaries."""
        return {
            "pli": pli.version,
            "manifest": pli.manifest_hash,
            "families": [
                {k: f.get(k) for k in ("id", "properties", "submission", "boundary")}
                for f in pli.families.values()
            ],
        }

    @app.tool()
    def check(family: str, property: str, submission: dict[str, Any],
              budget: float = 10.0) -> dict[str, Any]:
        """Run the PowerLib checker for one submission. Confirm the returned boundary with the user."""
        return run_check(pli, family, property, submission, budget).to_dict()

    @app.tool()
    def report_gap(question: str, context: str = "") -> str:
        """Link to open a PowerLib issue for a question PowerLib cannot answer. Nothing is sent."""
        return gap.issue_url(question, context, pli.version, pli.manifest_hash)

    app.run()
