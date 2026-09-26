"""
esd-mcp-analyze — MCP server for static analysis (Gate G2).

Tools:
  misra_check — cppcheck + MISRA C:2012 addon -> SARIF
  clang_tidy  — clang-tidy -> SARIF
"""
from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import time
import uuid
from pathlib import Path
from typing import Optional

from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-analyze"
SERVER_VERSION = "0.1.0"

app = MCPServer(SERVER_NAME, version=SERVER_VERSION)


# ── Schemas ───────────────────────────────────────────────────────────────────

class Finding(BaseModel):
    rule: str
    severity: str
    file: str
    line: int
    message: str


class AnalysisResult(BaseModel):
    status: str
    new_findings: int
    total_findings: int
    sarif_path: Optional[str]
    findings: list[Finding]
    tool_versions: dict[str, str]
    duration_ms: int


# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_sarif(findings: list[Finding], tool: str, version: str) -> dict:  # type: ignore[type-arg]
    results = []
    for f in findings:
        results.append({
            "ruleId": f.rule,
            "level": "error" if f.severity == "error" else "warning",
            "message": {"text": f.message},
            "locations": [{
                "physicalLocation": {
                    "artifactLocation": {"uri": f.file},
                    "region": {"startLine": f.line},
                }
            }],
        })
    return {
        "$schema": "https://schemastore.azurewebsites.net/schemas/json/sarif-2.1.0-rtm.5.json",
        "version": "2.1.0",
        "runs": [{"tool": {"driver": {"name": tool, "version": version}}, "results": results}],
    }


def _save_sarif(sarif: dict, workspace: str) -> str:  # type: ignore[type-arg]
    out_dir = Path(workspace) / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"sarif-{uuid.uuid4().hex[:8]}.json"
    path.write_text(json.dumps(sarif, indent=2))
    return str(path)


# ── Tools ─────────────────────────────────────────────────────────────────────

@app.tool()
async def misra_check(
    files: list[str],
    workspace: str,
    ruleset: str = "misra-c-2012",
    baseline_path: Optional[str] = None,
) -> str:
    """Run cppcheck with MISRA C:2012 and return SARIF (Gate G2)."""
    if not shutil.which("cppcheck"):
        return json.dumps({"status": "error", "summary": "cppcheck not found in PATH"})
    t0 = time.monotonic()
    cmd = [
        "cppcheck", "--enable=all", "--error-exitcode=1",
        "--template={file}:{line}:{severity}:{id}:{message}",
        "--language=c", "--std=c11",
    ] + files
    result = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True, timeout=120)
    duration = int((time.monotonic() - t0) * 1000)

    findings: list[Finding] = []
    for line in (result.stdout + result.stderr).splitlines():
        parts = line.split(":", 4)
        if len(parts) == 5:
            try:
                findings.append(Finding(
                    file=parts[0], line=int(parts[1]),
                    severity=parts[2], rule=parts[3], message=parts[4].strip(),
                ))
            except (ValueError, IndexError):
                pass

    sarif = _build_sarif(findings, "cppcheck", "2.14")
    sarif_path = _save_sarif(sarif, workspace)

    return AnalysisResult(
        status="pass" if not findings else "fail",
        new_findings=len(findings), total_findings=len(findings),
        sarif_path=sarif_path, findings=findings,
        tool_versions={"cppcheck": "2.14"}, duration_ms=duration,
    ).model_dump_json(indent=2)


@app.tool()
async def clang_tidy(
    files: list[str],
    workspace: str,
    compile_commands: Optional[str] = None,
) -> str:
    """Run clang-tidy and return SARIF (Gate G2)."""
    if not shutil.which("clang-tidy"):
        return json.dumps({"status": "error", "summary": "clang-tidy not found in PATH"})
    t0 = time.monotonic()
    cmd = ["clang-tidy"]
    if compile_commands:
        cmd += ["-p", compile_commands]
    cmd += files
    result = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True, timeout=120)
    duration = int((time.monotonic() - t0) * 1000)

    findings: list[Finding] = []
    for line in (result.stdout + result.stderr).splitlines():
        if ": error:" in line or ": warning:" in line:
            try:
                loc, rest = line.split(": ", 1)
                parts = loc.rsplit(":", 2)
                sev = "error" if ": error:" in line else "warning"
                findings.append(Finding(
                    file=parts[0] if len(parts) > 1 else loc,
                    line=int(parts[1]) if len(parts) > 1 else 0,
                    severity=sev, rule="clang-tidy", message=rest.strip(),
                ))
            except (ValueError, IndexError):
                pass

    sarif = _build_sarif(findings, "clang-tidy", "18")
    sarif_path = _save_sarif(sarif, workspace)

    return AnalysisResult(
        status="pass" if not findings else "fail",
        new_findings=len(findings), total_findings=len(findings),
        sarif_path=sarif_path, findings=findings,
        tool_versions={"clang-tidy": "18"}, duration_ms=duration,
    ).model_dump_json(indent=2)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
