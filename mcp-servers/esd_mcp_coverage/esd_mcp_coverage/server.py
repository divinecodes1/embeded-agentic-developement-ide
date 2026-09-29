"""
esd-mcp-coverage — MCP server for coverage measurement (Gate G4).

Tools:
  report — gcovr (line, branch, MC/DC) -> JSON summary
"""
from __future__ import annotations

import asyncio
import json
import math
import re
import shutil
import subprocess
import time
import uuid
from pathlib import Path

from esd_mcp_common import MCPServer, contained_path, workspace_path
from esd_mcp_common.runtime import tool_version
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-coverage"
SERVER_VERSION = "0.1.0"

app = MCPServer(SERVER_NAME, version=SERVER_VERSION)

LINE_THRESHOLD = 90.0
BRANCH_THRESHOLD = 80.0


# ── Schemas ───────────────────────────────────────────────────────────────────

class UncoveredItem(BaseModel):
    file: str
    function: str
    lines: list[int]


class CoverageResult(BaseModel):
    status: str
    summary: str = ""
    details: str = ""
    line_pct: float
    branch_pct: float
    mcdc_pct: float | None
    uncovered: list[UncoveredItem]
    json_path: str | None
    tool_versions: dict[str, str]
    duration_ms: int
    line_threshold: float
    branch_threshold: float


# ── Tools ─────────────────────────────────────────────────────────────────────

def coverage_metrics(data: dict) -> tuple[float, float, float | None, list[UncoveredItem]]:
    files = data.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("Coverage report contains no instrumented files")
    lines = [line for file in files for line in file.get("lines", []) if not line.get("gcovr/excluded", False)]
    if not lines:
        raise ValueError("Coverage report contains no executable lines")
    if any(not isinstance(line.get("count"), (float, int)) or line["count"] < 0 for line in lines):
        raise ValueError("Invalid execution count")
    branches = [b for line in lines for b in line.get("branches", []) if not b.get("gcovr/excluded", False)]
    if any(not isinstance(b.get("count"), (float, int)) or b["count"] < 0 for b in branches):
        raise ValueError("Invalid branch execution count")
    line_pct = 100 * sum(line["count"] > 0 for line in lines) / len(lines)
    branch_pct = 100 * sum(b["count"] > 0 for b in branches) / len(branches) if branches else 100.0
    conditions = [c for line in lines for c in line.get("conditions", [])]
    total = sum(c.get("count", 0) for c in conditions)
    covered = sum(c.get("covered", 0) for c in conditions)
    mcdc = 100 * covered / total if total else None
    uncovered = [UncoveredItem(file=file["file"], function="", lines=[line["line_number"]
                  for line in file.get("lines", []) if line.get("count") == 0 and not line.get("gcovr/excluded", False)]) for file in files]
    return line_pct, branch_pct, mcdc, [u for u in uncovered if u.lines]

@app.tool()
async def report(
    workspace: str,
    scope: str | None = None,
    metrics: list[str] | None = None,
    build_dir: str = "build/ceedling",
    line_threshold: float = LINE_THRESHOLD,
    branch_threshold: float = BRANCH_THRESHOLD,
) -> str:
    """Generate gcovr coverage report (Gate G4)."""
    root = workspace_path(workspace)
    build = contained_path(root, build_dir)
    if any(not math.isfinite(t) or not 0 <= t <= 100 for t in (line_threshold, branch_threshold)):
        raise ValueError("Coverage thresholds must be finite percentages")
    requested = metrics or ["line", "branch"]
    if set(requested) - {"line", "branch", "mcdc"}:
        raise ValueError("Unknown coverage metric")
    if not shutil.which("gcovr"):
        return json.dumps({"status": "error", "summary": "gcovr not found in PATH"})

    out_dir = contained_path(root, "evidence")
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path = str(out_dir / f"coverage-{uuid.uuid4().hex[:8]}.json")

    cmd = ["gcovr", "--root", workspace, "--json", json_path, "--json-pretty"]
    cmd += ["--filter", scope or re.escape(str(root / "src"))]
    if build.exists():
        cmd.append(str(build))

    t0 = time.monotonic()
    proc = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True, timeout=120)
    duration = int((time.monotonic() - t0) * 1000)

    line_pct = branch_pct = 0.0
    uncovered: list[UncoveredItem] = []
    mcdc_pct = None
    valid = False
    summary = "Coverage command failed or report is missing"

    if proc.returncode == 0 and Path(json_path).exists():
        try:
            data = json.loads(Path(json_path).read_text())
            line_pct, branch_pct, mcdc_pct, uncovered = coverage_metrics(data)
            valid = True
            summary = f"Line {line_pct:.2f}% >= {line_threshold}%; branch {branch_pct:.2f}% >= {branch_threshold}%"
            if "mcdc" in requested and mcdc_pct is None:
                valid, summary = False, "MC/DC requested but report provides no MC/DC data"
        except (ValueError, TypeError, KeyError) as exc:
            summary = f"Invalid coverage evidence: {exc}"

    return CoverageResult(
        status=("pass" if line_pct >= line_threshold and branch_pct >= branch_threshold else "fail") if valid else "error",
        summary=summary, details=(proc.stdout + proc.stderr)[-16000:],
        line_pct=line_pct, branch_pct=branch_pct, mcdc_pct=mcdc_pct,
        uncovered=uncovered,
        json_path=json_path if Path(json_path).exists() else None,
        tool_versions={"gcovr": tool_version("gcovr")}, duration_ms=duration,
        line_threshold=line_threshold, branch_threshold=branch_threshold,
    ).model_dump_json(indent=2)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
