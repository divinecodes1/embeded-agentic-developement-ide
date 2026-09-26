"""
esd-mcp-coverage — MCP server for coverage measurement.

Tools:
  coverage.report — gcovr (line, branch, MC/DC) → JSON summary

Gate G4 result schema:
  { status, line_pct, branch_pct, mcdc_pct, uncovered[], json_path }
"""
from __future__ import annotations

import json
import subprocess
import shutil
import time
import uuid
from pathlib import Path
from typing import Optional

from mcp.server import Server
from mcp.server.stdio import stdio_server
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-coverage"
SERVER_VERSION = "0.1.0"

app = Server(SERVER_NAME)

class UncoveredItem(BaseModel):
    file: str
    function: str
    lines: list[int]

class CoverageResult(BaseModel):
    status: str
    line_pct: float
    branch_pct: float
    mcdc_pct: Optional[float]
    uncovered: list[UncoveredItem]
    json_path: Optional[str]
    tool_versions: dict[str, str]
    duration_ms: int
    # Gate G4 thresholds used
    line_threshold: float
    branch_threshold: float

LINE_THRESHOLD = 90.0
BRANCH_THRESHOLD = 80.0

@app.tool()
async def report(
    workspace: str,
    scope: Optional[str] = None,
    metrics: Optional[list[str]] = None,
    build_dir: str = "build/ceedling",
) -> str:
    """
    Generate coverage report using gcovr.

    input : { workspace, scope?, metrics?, build_dir? }
    output: CoverageResult JSON
    """
    t0 = time.monotonic()
    metrics = metrics or ["line", "branch"]

    if not shutil.which("gcovr"):
        return json.dumps({"status": "error", "summary": "gcovr not found"})

    out_dir = Path(workspace) / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = str(out_dir / f"coverage-{uuid.uuid4().hex[:8]}.json")

    cmd = [
        "gcovr",
        "--root", workspace,
        "--json", json_path,
        "--json-pretty",
    ]
    if scope:
        cmd += ["--filter", scope]

    result = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True, timeout=120)
    duration = int((time.monotonic() - t0) * 1000)

    line_pct = branch_pct = 0.0
    uncovered: list[UncoveredItem] = []

    if Path(json_path).exists():
        try:
            data = json.loads(Path(json_path).read_text())
            line_pct = float(data.get("line_percent", 0.0))
            branch_pct = float(data.get("branch_percent", 0.0))
            for f in data.get("files", []):
                uncov_lines = [
                    ln["line_number"]
                    for ln in f.get("lines", [])
                    if ln.get("count", 0) == 0
                ]
                if uncov_lines:
                    uncovered.append(UncoveredItem(
                        file=f.get("filename", ""),
                        function="",
                        lines=uncov_lines[:20],  # cap to keep response size reasonable
                    ))
        except Exception:
            pass

    passes_g4 = line_pct >= LINE_THRESHOLD and branch_pct >= BRANCH_THRESHOLD

    output = CoverageResult(
        status="pass" if passes_g4 else "fail",
        line_pct=line_pct,
        branch_pct=branch_pct,
        mcdc_pct=None,   # MC/DC enabled from M4 with GCC 14 -fcondition-coverage
        uncovered=uncovered,
        json_path=json_path if Path(json_path).exists() else None,
        tool_versions={"gcovr": "8.2"},
        duration_ms=duration,
        line_threshold=LINE_THRESHOLD,
        branch_threshold=BRANCH_THRESHOLD,
    )
    return output.model_dump_json(indent=2)

def main() -> None:
    import asyncio
    asyncio.run(stdio_server(app))

if __name__ == "__main__":
    main()
