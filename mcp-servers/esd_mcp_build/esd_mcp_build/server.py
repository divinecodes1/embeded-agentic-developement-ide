"""
esd-mcp-build — MCP server for CMake build operations.

Tools:
  configure   — cmake --preset <preset>
  build       — cmake --build <dir>
  clean       — cmake --build <dir> --target clean
  size_report — arm-none-eabi-size -> JSON size breakdown
"""
from __future__ import annotations

import asyncio
import json
import pathlib
import re
import shutil
import subprocess
import time

from esd_mcp_common import MCPServer
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-build"
SERVER_VERSION = "0.1.0"

app = MCPServer(SERVER_NAME, version=SERVER_VERSION)


# ── Schemas ───────────────────────────────────────────────────────────────────

class GateResult(BaseModel):
    status: str                       # "pass" | "fail" | "error"
    summary: str
    details: str
    tool_versions: dict[str, str]
    duration_ms: int
    evidence_path: str | None = None


# ── Helpers ───────────────────────────────────────────────────────────────────

def _run(cmd: list[str], cwd: str, timeout: int = 120) -> tuple[int, str, str]:
    result = subprocess.run(
        cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout
    )
    return result.returncode, result.stdout, result.stderr


def _tool_versions() -> dict[str, str]:
    versions: dict[str, str] = {}
    for tool, args in [("cmake", ["--version"]), ("ninja", ["--version"]), ("gcc", ["--version"])]:
        if shutil.which(tool):
            try:
                out = subprocess.check_output([tool, *args], text=True, timeout=5)
                versions[tool] = out.split("\n")[0].strip()
            except Exception:
                versions[tool] = "unknown"
    return versions


# A cache created for a different source or binary directory can never be
# reconfigured in place: CMake refuses before reading the preset. It happens
# whenever the same checkout is configured both on the host and in a container,
# which is the normal way the portal is used. The cache is regenerable, so
# discard it and retry once rather than handing the user an unfixable gate.
_STALE_CACHE = re.compile(
    r"current CMakeCache\.txt directory (?P<dir>.+?)/CMakeCache\.txt is different"
    r"|does not match the source \"(?P<src>.+?)\" used to generate cache"
)


def _discard_stale_cache(workspace: str, output: str) -> str | None:
    """Delete a CMake cache that was generated elsewhere. Returns the dir, or None."""
    match = _STALE_CACHE.search(output)
    if not match:
        return None
    root = pathlib.Path(workspace).resolve()
    reported = match.group("dir")
    candidates = [pathlib.Path(reported)] if reported else []
    # The "source does not match" variant names no binary dir; fall back to the
    # preset's conventional location.
    candidates.append(root / "build" / "host")
    for candidate in candidates:
        try:
            binary_dir = candidate.resolve()
        except OSError:
            continue
        if not binary_dir.is_relative_to(root) or binary_dir == root:
            continue
        cache = binary_dir / "CMakeCache.txt"
        if not cache.exists():
            continue
        cache.unlink()
        shutil.rmtree(binary_dir / "CMakeFiles", ignore_errors=True)
        return str(binary_dir)
    return None


# ── Tools ─────────────────────────────────────────────────────────────────────

@app.tool()
async def configure(workspace: str, preset: str = "host-test") -> str:
    """Configure a CMake project using a named preset (Gate G1 prerequisite)."""
    t0 = time.monotonic()
    recovered: str | None = None
    try:
        rc, stdout, stderr = _run(["cmake", "--preset", preset], cwd=workspace)
        if rc != 0:
            recovered = _discard_stale_cache(workspace, stdout + stderr)
            if recovered:
                rc, stdout, stderr = _run(["cmake", "--preset", preset], cwd=workspace)
    except Exception as exc:
        return json.dumps({"status": "error", "summary": str(exc)})
    duration = int((time.monotonic() - t0) * 1000)
    note = f" (discarded a stale CMake cache in {recovered})" if recovered else ""
    result = GateResult(
        status="pass" if rc == 0 else "fail",
        summary=f"cmake --preset {preset} {'succeeded' if rc == 0 else 'FAILED'}{note}",
        details=(stdout + stderr)[:4096],
        tool_versions=_tool_versions(),
        duration_ms=duration,
    )
    return result.model_dump_json(indent=2)


@app.tool()
async def build(
    workspace: str,
    build_dir: str | None = None,
    preset: str | None = None,
) -> str:
    """Build a CMake project (Gate G1)."""
    t0 = time.monotonic()
    try:
        cmd = (
            ["cmake", "--build", "--preset", preset]
            if preset
            else ["cmake", "--build", build_dir or "build/host"]
        )
        rc, stdout, stderr = _run(cmd, cwd=workspace)
    except Exception as exc:
        return json.dumps({"status": "error", "summary": str(exc)})
    duration = int((time.monotonic() - t0) * 1000)
    result = GateResult(
        status="pass" if rc == 0 else "fail",
        summary=f"Build {'succeeded' if rc == 0 else 'FAILED'} in {duration} ms",
        details=(stdout + stderr)[:4096],
        tool_versions=_tool_versions(),
        duration_ms=duration,
    )
    return result.model_dump_json(indent=2)


@app.tool()
async def clean(workspace: str, build_dir: str = "build/host") -> str:
    """Clean CMake build artefacts."""
    t0 = time.monotonic()
    try:
        rc, stdout, stderr = _run(
            ["cmake", "--build", build_dir, "--target", "clean"], cwd=workspace
        )
    except Exception as exc:
        return json.dumps({"status": "error", "summary": str(exc)})
    duration = int((time.monotonic() - t0) * 1000)
    result = GateResult(
        status="pass" if rc == 0 else "fail",
        summary="Clean complete" if rc == 0 else "Clean FAILED",
        details=(stdout + stderr)[:2048],
        tool_versions=_tool_versions(),
        duration_ms=duration,
    )
    return result.model_dump_json(indent=2)


@app.tool()
async def size_report(elf_path: str) -> str:
    """Run arm-none-eabi-size on an ELF file and return a JSON size breakdown."""
    if not shutil.which("arm-none-eabi-size"):
        return json.dumps({"status": "error", "summary": "arm-none-eabi-size not found in PATH"})
    t0 = time.monotonic()
    try:
        rc, stdout, stderr = _run(["arm-none-eabi-size", elf_path], cwd=".")
    except Exception as exc:
        return json.dumps({"status": "error", "summary": str(exc)})
    duration = int((time.monotonic() - t0) * 1000)
    lines = stdout.strip().split("\n")
    parsed: dict[str, str] = {}
    if len(lines) >= 2:
        header = lines[0].split()
        values = lines[1].split()
        parsed = dict(zip(header, values))
    result = GateResult(
        status="pass" if rc == 0 else "fail",
        summary=f"size: text={parsed.get('text','?')} data={parsed.get('data','?')} bss={parsed.get('bss','?')}",
        details=stdout + stderr,
        tool_versions={"arm-none-eabi-size": "see output"},
        duration_ms=duration,
    )
    return result.model_dump_json(indent=2)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
