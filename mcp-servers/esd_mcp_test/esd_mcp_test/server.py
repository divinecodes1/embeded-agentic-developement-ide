"""
esd-mcp-test — MCP server for unit test execution (Gate G3).

Tools:
  run_unit_tests — Ceedling or GoogleTest -> JUnit XML summary
"""
from __future__ import annotations

import asyncio
import json
import shutil
import subprocess
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional

from mcp.server.mcpserver import MCPServer
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-test"
SERVER_VERSION = "0.1.0"

app = MCPServer(SERVER_NAME, version=SERVER_VERSION)


# ── Schemas ───────────────────────────────────────────────────────────────────

class Failure(BaseModel):
    test: str
    message: str
    file: str
    line: int


class TestResult(BaseModel):
    status: str
    passed: int
    failed: int
    skipped: int
    junit_path: Optional[str]
    failures: list[Failure]
    tool_versions: dict[str, str]
    duration_ms: int


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_junit(junit_path: str) -> tuple[int, int, int, list[Failure]]:
    try:
        tree = ET.parse(junit_path)
        root = tree.getroot()
        suites = root.findall("testsuite") or [root]
        passed = skipped = failed = 0
        failures: list[Failure] = []
        for suite in suites:
            tests = int(suite.get("tests", 0))
            errs = int(suite.get("errors", 0))
            fails = int(suite.get("failures", 0))
            passed += tests - errs - fails
            failed += errs + fails
            skipped += int(suite.get("skipped", 0))
            for tc in suite.findall("testcase"):
                for fail_el in tc.findall("failure") + tc.findall("error"):
                    failures.append(Failure(
                        test=tc.get("name", "unknown"),
                        message=fail_el.text or fail_el.get("message", ""),
                        file=tc.get("classname", "").replace(".", "/") + ".c",
                        line=0,
                    ))
        return passed, failed, skipped, failures
    except Exception as e:
        return 0, 0, 0, [Failure(test="parse_error", message=str(e), file="", line=0)]


# ── Tools ─────────────────────────────────────────────────────────────────────

@app.tool()
async def run_unit_tests(
    workspace: str,
    module: Optional[str] = None,
    framework: str = "ceedling",
) -> str:
    """Run unit tests and return a Gate G3 result."""
    t0 = time.monotonic()

    if framework == "ceedling":
        if not shutil.which("ceedling"):
            return json.dumps({"status": "error", "summary": "ceedling not found in PATH"})
        target = f"test:{module}" if module else "test:all"
        proc = subprocess.run(
            ["ceedling", target],
            cwd=workspace, capture_output=True, text=True, timeout=300,
        )
        junit_candidates = list(Path(workspace).glob("build/ceedling/artifacts/**/*.xml"))
        junit_path: Optional[str] = str(junit_candidates[0]) if junit_candidates else None

    elif framework == "gtest":
        binary = Path(workspace) / "build" / "tests" / "run_tests"
        junit_path = str(Path(workspace) / "build" / "test_results.xml")
        proc = subprocess.run(
            [str(binary), f"--gtest_output=xml:{junit_path}"],
            cwd=workspace, capture_output=True, text=True, timeout=300,
        )
    else:
        return json.dumps({"status": "error", "summary": f"Unknown framework: {framework}"})

    duration = int((time.monotonic() - t0) * 1000)

    if junit_path and Path(junit_path).exists():
        passed, failed, skipped, failures = _parse_junit(junit_path)
    else:
        passed = skipped = 0
        failed = 1 if proc.returncode != 0 else 0
        failures = []

    return TestResult(
        status="pass" if failed == 0 and proc.returncode == 0 else "fail",
        passed=passed, failed=failed, skipped=skipped,
        junit_path=junit_path, failures=failures,
        tool_versions={framework: "0.32.0" if framework == "ceedling" else "1.14"},
        duration_ms=duration,
    ).model_dump_json(indent=2)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
