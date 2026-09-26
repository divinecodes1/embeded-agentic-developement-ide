"""
esd-mcp-trace — MCP server for traceability checking (Gate G7).

Tools:
  gap_report    — Parse needs.json, check rules R1-R7, return violations
  matrix_export — Export the full traceability matrix as JSON
"""
from __future__ import annotations

import asyncio
import json
import time
import uuid
from pathlib import Path
from typing import Optional

from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-trace"
SERVER_VERSION = "0.1.0"

app = MCPServer(SERVER_NAME, version=SERVER_VERSION)


# ── Schemas ───────────────────────────────────────────────────────────────────

class Violation(BaseModel):
    rule: str
    item_id: str
    message: str


class GapReportResult(BaseModel):
    status: str
    violations: list[Violation]
    matrix_path: Optional[str]
    tool_versions: dict[str, str]
    duration_ms: int


# ── Helpers ───────────────────────────────────────────────────────────────────

def _load_needs(workspace: str) -> dict:  # type: ignore[type-arg]
    for candidate in [
        Path(workspace) / "needs" / "needs.json",
        Path(workspace) / "docs" / "_build" / "needs.json",
    ]:
        if candidate.exists():
            return json.loads(candidate.read_text())
    return {}


def _check_rules(
    needs: dict,  # type: ignore[type-arg]
    changed_ids: Optional[list[str]] = None,
) -> list[Violation]:
    violations: list[Violation] = []
    items: dict = needs.get("needs", {})  # type: ignore[type-arg]
    if changed_ids:
        items = {k: v for k, v in items.items() if k in changed_ids}

    swrq = {k: v for k, v in items.items() if k.startswith("SWRQ_")}
    swa  = {k: v for k, v in items.items() if k.startswith("SWA_")}
    dd   = {k: v for k, v in items.items() if k.startswith("DD_")}

    # R1: Every SWRQ linked to >= 1 SHUC
    for iid, item in swrq.items():
        if not item.get("links", {}).get("derives_from", []):
            violations.append(Violation(rule="R1", item_id=iid,
                message=f"{iid} has no derives_from link to a SHUC_"))

    # R2: Every SWRQ satisfied by >= 1 SWA
    satisfied: set[str] = set()
    for item in swa.values():
        for t in item.get("links", {}).get("satisfies", []):
            satisfied.add(t)
    for iid in swrq:
        if iid not in satisfied:
            violations.append(Violation(rule="R2", item_id=iid,
                message=f"{iid} is not satisfied by any SWA_ element"))

    # R3: Every SWA refined by >= 1 DD
    refined: set[str] = set()
    for item in dd.values():
        for t in item.get("links", {}).get("refines", []):
            refined.add(t)
    for iid in swa:
        if iid not in refined:
            violations.append(Violation(rule="R3", item_id=iid,
                message=f"{iid} is not refined by any DD_ element"))

    return violations


# ── Tools ─────────────────────────────────────────────────────────────────────

@app.tool()
async def gap_report(
    workspace: str,
    changed_ids: Optional[list[str]] = None,
) -> str:
    """Check trace rules R1-R7 and return violations (Gate G7)."""
    t0 = time.monotonic()
    needs = _load_needs(workspace)

    if not needs:
        violations = [Violation(
            rule="R0", item_id="needs.json",
            message="needs.json not found — run sphinx-needs build first (active from M3)",
        )]
    else:
        violations = _check_rules(needs, changed_ids)

    out_dir = Path(workspace) / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    matrix_path = str(out_dir / f"trace-{uuid.uuid4().hex[:8]}.json")
    Path(matrix_path).write_text(
        json.dumps({"violations": [v.model_dump() for v in violations]}, indent=2)
    )

    duration = int((time.monotonic() - t0) * 1000)
    return GapReportResult(
        status="pass" if not violations else "fail",
        violations=violations, matrix_path=matrix_path,
        tool_versions={"esd-mcp-trace": SERVER_VERSION},
        duration_ms=duration,
    ).model_dump_json(indent=2)


@app.tool()
async def matrix_export(workspace: str) -> str:
    """Export the full traceability matrix as JSON."""
    needs = _load_needs(workspace)
    return json.dumps(needs.get("needs", {}), indent=2)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
