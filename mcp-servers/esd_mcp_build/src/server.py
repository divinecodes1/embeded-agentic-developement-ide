"""
esd-mcp-build — MCP server for CMake build operations.

Tools:
  build.configure   — cmake --preset <preset>
  build.build       — cmake --build <dir>
  build.clean       — cmake --build <dir> --target clean
  build.size_report — arm-none-eabi-size output parsed to JSON

All tools run inside the esd-ai-toolchain container (or natively if
TOOLCHAIN_MODE=native). Results include gate-compatible status fields.
"""
from __future__ import annotations

import subprocess
import shutil
import json
import time
from pathlib import Path
from typing import Optional

from mcp.server import Server
from mcp.server.stdio import stdio_server
from mcp.types import Tool, TextContent
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-build"
SERVER_VERSION = "0.1.0"

app = Server(SERVER_NAME)

# ── Pydantic schemas ──────────────────────────────────────────────────────────

class ConfigureInput(BaseModel):
    workspace: str
    preset: str = "host-test"

class BuildInput(BaseModel):
    workspace: str
    build_dir: Optional[str] = None
    preset: Optional[str] = None

class CleanInput(BaseModel):
    workspace: str
    build_dir: str = "build/host"

class SizeReportInput(BaseModel):
    elf_path: str

class GateResult(BaseModel):
    status: str          # "pass" | "fail" | "error"
    summary: str
    details: str
    tool_versions: dict[str, str]
    duration_ms: int
    evidence_path: Optional[str] = None

# ── Tool implementations ──────────────────────────────────────────────────────

def _run(cmd: list[str], cwd: str, timeout: int = 120) -> tuple[int, str, str]:
    """Run a subprocess and return (returncode, stdout, stderr)."""
    t0 = time.monotonic()
    result = subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout
    )
    return result.returncode, result.stdout, result.stderr

def _tool_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for tool, args in [("cmake", ["--version"]), ("ninja", ["--version"]), ("gcc", ["--version"])]:
        if shutil.which(tool):
            try:
                out = subprocess.check_output([tool] + args, text=True, timeout=5)
                versions[tool] = out.split("\n")[0]
            except Exception:
                versions[tool] = "unknown"
    return versions

@app.tool()
async def configure(workspace: str, preset: str = "host-test") -> str:
    """Configure a CMake project using a named preset."""
    t0 = time.monotonic()
    rc, stdout, stderr = _run(
        ["cmake", "--preset", preset], cwd=workspace
    )
    duration = int((time.monotonic() - t0) * 1000)
    status = "pass" if rc == 0 else "fail"
    result = GateResult(
        status=status,
        summary=f"cmake --preset {preset} {'succeeded' if rc == 0 else 'failed'}",
        details=stdout + stderr,
        tool_versions=_tool_versions(),
        duration_ms=duration,
    )
    return result.model_dump_json(indent=2)

@app.tool()
async def build(workspace: str, build_dir: Optional[str] = None, preset: Optional[str] = None) -> str:
    """Build a CMake project."""
    t0 = time.monotonic()
    if preset:
        cmd = ["cmake", "--build", "--preset", preset]
    else:
        cmd = ["cmake", "--build", build_dir or "build/host"]
    rc, stdout, stderr = _run(cmd, cwd=workspace)
    duration = int((time.monotonic() - t0) * 1000)
    status = "pass" if rc == 0 else "fail"
    result = GateResult(
        status=status,
        summary=f"Build {'succeeded' if rc == 0 else 'FAILED'} in {duration}ms",
        details=stdout + stderr,
        tool_versions=_tool_versions(),
        duration_ms=duration,
    )
    return result.model_dump_json(indent=2)

@app.tool()
async def clean(workspace: str, build_dir: str = "build/host") -> str:
    """Clean CMake build artefacts."""
    t0 = time.monotonic()
    rc, stdout, stderr = _run(
        ["cmake", "--build", build_dir, "--target", "clean"], cwd=workspace
    )
    duration = int((time.monotonic() - t0) * 1000)
    result = GateResult(
        status="pass" if rc == 0 else "fail",
        summary="Clean complete" if rc == 0 else "Clean failed",
        details=stdout + stderr,
        tool_versions=_tool_versions(),
        duration_ms=duration,
    )
    return result.model_dump_json(indent=2)

@app.tool()
async def size_report(elf_path: str) -> str:
    """Run arm-none-eabi-size on an ELF and return JSON size breakdown."""
    t0 = time.monotonic()
    if not shutil.which("arm-none-eabi-size"):
        return json.dumps({"status": "error", "summary": "arm-none-eabi-size not found"})
    rc, stdout, stderr = _run(["arm-none-eabi-size", elf_path], cwd=".")
    duration = int((time.monotonic() - t0) * 1000)
    lines = stdout.strip().split("\n")
    parsed: dict[str, object] = {"raw": stdout}
    if len(lines) >= 2:
        header = lines[0].split()
        values = lines[1].split()
        parsed = dict(zip(header, values))
    result = GateResult(
        status="pass" if rc == 0 else "fail",
        summary=f"size: {parsed}",
        details=stdout + stderr,
        tool_versions={"arm-none-eabi-size": "see output"},
        duration_ms=duration,
    )
    return result.model_dump_json(indent=2)

# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    import asyncio
    asyncio.run(stdio_server(app))

if __name__ == "__main__":
    main()
