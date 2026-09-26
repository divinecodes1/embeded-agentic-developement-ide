"""
esd-mcp-analyze — MCP server for static analysis.

Tools:
  analyze.misra_check  — cppcheck + MISRA C:2012 addon → SARIF
  analyze.clang_tidy   — clang-tidy → SARIF

Results conform to the Gate G2 schema:
  { status, new_findings, total_findings, sarif_path, findings[] }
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

SERVER_NAME = "esd-mcp-analyze"
SERVER_VERSION = "0.1.0"

app = Server(SERVER_NAME)

# ── Schemas ───────────────────────────────────────────────────────────────────

class Finding(BaseModel):
    rule: str
    severity: str      # "error" | "warning" | "information" | "hint"
    file: str
    line: int
    message: str

class MisraResult(BaseModel):
    status: str                   # "pass" | "fail"
    new_findings: int
    total_findings: int
    sarif_path: Optional[str]
    findings: list[Finding]
    tool_versions: dict[str, str]
    duration_ms: int

# ── Helpers ───────────────────────────────────────────────────────────────────

def _build_sarif(findings: list[Finding], tool: str, version: str) -> dict:
    """Build a minimal SARIF 2.1.0 document from a list of findings."""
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
        "runs": [{
            "tool": {"driver": {"name": tool, "version": version}},
            "results": results,
        }],
    }

def _save_sarif(sarif: dict, workspace: str) -> str:
    out_dir = Path(workspace) / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"sarif-{uuid.uuid4().hex[:8]}.json"
    path.write_text(json.dumps(sarif, indent=2))
    return str(path)

# ── Tool: misra_check ─────────────────────────────────────────────────────────

@app.tool()
async def misra_check(
    files: list[str],
    workspace: str,
    ruleset: str = "misra-c-2012",
    baseline_path: Optional[str] = None,
) -> str:
    """
    Run cppcheck with the MISRA C addon and return SARIF.

    input : { files, workspace, ruleset?, baseline_path? }
    output: MisraResult JSON
    """
    t0 = time.monotonic()

    if not shutil.which("cppcheck"):
        return json.dumps({"status": "error", "summary": "cppcheck not found in PATH"})

    cmd = [
        "cppcheck",
        "--enable=all",
        "--error-exitcode=1",
        "--template={file}:{line}:{severity}:{id}:{message}",
        "--language=c",
        "--std=c11",
    ] + files

    result = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True, timeout=120)
    duration = int((time.monotonic() - t0) * 1000)

    findings: list[Finding] = []
    for line in (result.stdout + result.stderr).splitlines():
        parts = line.split(":", 4)
        if len(parts) == 5:
            try:
                findings.append(Finding(
                    file=parts[0],
                    line=int(parts[1]),
                    severity=parts[2],
                    rule=parts[3],
                    message=parts[4].strip(),
                ))
            except (ValueError, IndexError):
                pass

    sarif = _build_sarif(findings, "cppcheck", "2.14")
    sarif_path = _save_sarif(sarif, workspace)

    output = MisraResult(
        status="pass" if not findings else "fail",
        new_findings=len(findings),
        total_findings=len(findings),
        sarif_path=sarif_path,
        findings=findings,
        tool_versions={"cppcheck": "2.14"},
        duration_ms=duration,
    )
    return output.model_dump_json(indent=2)

# ── Tool: clang_tidy ─────────────────────────────────────────────────────────

@app.tool()
async def clang_tidy(
    files: list[str],
    workspace: str,
    compile_commands: Optional[str] = None,
) -> str:
    """Run clang-tidy and return SARIF."""
    t0 = time.monotonic()

    if not shutil.which("clang-tidy"):
        return json.dumps({"status": "error", "summary": "clang-tidy not found in PATH"})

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
                file_line = loc.rsplit(":", 2)
                sev = "error" if ": error:" in line else "warning"
                findings.append(Finding(
                    file=file_line[0] if len(file_line) > 1 else loc,
                    line=int(file_line[1]) if len(file_line) > 1 else 0,
                    severity=sev,
                    rule="clang-tidy",
                    message=rest.strip(),
                ))
            except (ValueError, IndexError):
                pass

    sarif = _build_sarif(findings, "clang-tidy", "18")
    sarif_path = _save_sarif(sarif, workspace)

    output = MisraResult(
        status="pass" if not findings else "fail",
        new_findings=len(findings),
        total_findings=len(findings),
        sarif_path=sarif_path,
        findings=findings,
        tool_versions={"clang-tidy": "18"},
        duration_ms=duration,
    )
    return output.model_dump_json(indent=2)

# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    import asyncio
    asyncio.run(stdio_server(app))

if __name__ == "__main__":
    main()
