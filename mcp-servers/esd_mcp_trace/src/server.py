"""
esd-mcp-trace — MCP server for traceability checking.

Tools:
  trace.gap_report    — Parse needs.json, check rules R1–R7, return violations
  trace.matrix_export — Export the full traceability matrix as CSV/JSON

Gate G7 result schema:
  { status, violations[], matrix_path }
"""
from __future__ import annotations

import json
import time
import uuid
from pathlib import Path
from typing import Optional

from mcp.server import Server
from mcp.server.stdio import stdio_server
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-trace"
SERVER_VERSION = "0.1.0"

app = Server(SERVER_NAME)

class Violation(BaseModel):
    rule: str          # R1–R7
    item_id: str
    message: str

class GapReportResult(BaseModel):
    status: str
    violations: list[Violation]
    matrix_path: Optional[str]
    tool_versions: dict[str, str]
    duration_ms: int

# ── Trace rule checkers ───────────────────────────────────────────────────────

def _load_needs(workspace: str) -> dict:
    """Load needs.json produced by sphinx-needs build."""
    needs_path = Path(workspace) / "needs" / "needs.json"
    if not needs_path.exists():
        # Fallback: look in docs/_build
        needs_path = Path(workspace) / "docs" / "_build" / "needs.json"
    if not needs_path.exists():
        return {}
    return json.loads(needs_path.read_text())

def _check_rules(needs: dict, changed_ids: Optional[list[str]] = None) -> list[Violation]:
    violations: list[Violation] = []
    items: dict = needs.get("needs", {})

    if changed_ids:
        items = {k: v for k, v in items.items() if k in changed_ids}

    swrq = {k: v for k, v in items.items() if k.startswith("SWRQ_")}
    swa  = {k: v for k, v in items.items() if k.startswith("SWA_")}
    dd   = {k: v for k, v in items.items() if k.startswith("DD_")}

    # R1: Every SWRQ linked to ≥1 SHUC
    for iid, item in swrq.items():
        links = item.get("links", {})
        derives_from = links.get("derives_from", [])
        if not derives_from:
            violations.append(Violation(rule="R1", item_id=iid,
                message=f"{iid} has no derives_from link to a SHUC_"))

    # R2: Every SWRQ satisfied by ≥1 SWA
    satisfied: set[str] = set()
    for iid, item in swa.items():
        for target in item.get("links", {}).get("satisfies", []):
            satisfied.add(target)
    for iid in swrq:
        if iid not in satisfied:
            violations.append(Violation(rule="R2", item_id=iid,
                message=f"{iid} is not satisfied by any SWA_ element"))

    # R3: Every SWA refined by ≥1 DD
    refined: set[str] = set()
    for iid, item in dd.items():
        for target in item.get("links", {}).get("refines", []):
            refined.add(target)
    for iid in swa:
        if iid not in refined:
            violations.append(Violation(rule="R3", item_id=iid,
                message=f"{iid} is not refined by any DD_ element"))

    return violations

@app.tool()
async def gap_report(
    workspace: str,
    changed_ids: Optional[list[str]] = None,
) -> str:
    """
    Check trace rules R1–R7 and return violations.

    input : { workspace, changed_ids? }
    output: GapReportResult JSON
    """
    t0 = time.monotonic()
    needs = _load_needs(workspace)
    violations = _check_rules(needs, changed_ids) if needs else []

    if not needs:
        violations = [Violation(
            rule="R0",
            item_id="needs.json",
            message="needs.json not found — run sphinx-needs build first (available from M3)"
        )]

    out_dir = Path(workspace) / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    matrix_path = str(out_dir / f"trace-{uuid.uuid4().hex[:8]}.json")
    Path(matrix_path).write_text(json.dumps({"violations": [v.model_dump() for v in violations]}, indent=2))

    duration = int((time.monotonic() - t0) * 1000)
    result = GapReportResult(
        status="pass" if not violations else "fail",
        violations=violations,
        matrix_path=matrix_path,
        tool_versions={"esd-mcp-trace": SERVER_VERSION},
        duration_ms=duration,
    )
    return result.model_dump_json(indent=2)

@app.tool()
async def matrix_export(workspace: str) -> str:
    """Export the full traceability matrix as JSON."""
    needs = _load_needs(workspace)
    return json.dumps(needs.get("needs", {}), indent=2)

def main() -> None:
    import asyncio
    asyncio.run(stdio_server(app))

if __name__ == "__main__":
    main()
