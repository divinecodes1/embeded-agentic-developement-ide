"""
esd-mcp-test — MCP server for unit test execution.

Tools:
  test.run_unit_tests — Ceedling or GoogleTest → JUnit XML summary

Gate G3 result schema:
  { status, passed, failed, skipped, junit_path, failures[] }
"""
from __future__ import annotations

import json
import subprocess
import shutil
import time
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Optional

from mcp.server import Server
from mcp.server.stdio import stdio_server
from pydantic import BaseModel

SERVER_NAME = "esd-mcp-test"
SERVER_VERSION = "0.1.0"

app = Server(SERVER_NAME)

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

def _parse_junit(junit_path: str) -> tuple[int, int, int, list[Failure]]:
    """Parse JUnit XML and return (passed, failed, skipped, failures)."""
    try:
        tree = ET.parse(junit_path)
        root = tree.getroot()
        suites = root.findall("testsuite") or [root]
        passed = skipped = failed = 0
        failures: list[Failure] = []
        for suite in suites:
            passed  += int(suite.get("tests", 0)) - int(suite.get("failures", 0)) - int(suite.get("errors", 0))
            failed  += int(suite.get("failures", 0)) + int(suite.get("errors", 0))
            skipped += int(suite.get("skipped", 0))
            for tc in suite.findall("testcase"):
                for fail in tc.findall("failure") + tc.findall("error"):
                    failures.append(Failure(
                        test=tc.get("name", "unknown"),
                        message=fail.text or fail.get("message", ""),
                        file=tc.get("classname", "").replace(".", "/") + ".c",
                        line=0,
                    ))
        return passed, failed, skipped, failures
    except Exception as e:
        return 0, 0, 0, [Failure(test="parse", message=str(e), file="", line=0)]

@app.tool()
async def run_unit_tests(
    workspace: str,
    module: Optional[str] = None,
    framework: str = "ceedling",
) -> str:
    """
    Run unit tests and return a Gate G3 result.

    input : { workspace, module?, framework: "ceedling"|"gtest" }
    output: TestResult JSON
    """
    t0 = time.monotonic()

    if framework == "ceedling":
        if not shutil.which("ceedling"):
            return json.dumps({"status": "error", "summary": "ceedling not found"})
        target = f"test:{module}" if module else "test:all"
        result = subprocess.run(
            ["ceedling", target],
            cwd=workspace, capture_output=True, text=True, timeout=300
        )
        junit_candidates = list(Path(workspace).glob("build/ceedling/artifacts/**/*.xml"))
        junit_path = str(junit_candidates[0]) if junit_candidates else None
    elif framework == "gtest":
        # GoogleTest: assume binary is at build/tests/run_tests
        binary = Path(workspace) / "build" / "tests" / "run_tests"
        junit_path = str(Path(workspace) / "build" / "test_results.xml")
        result = subprocess.run(
            [str(binary), f"--gtest_output=xml:{junit_path}"],
            cwd=workspace, capture_output=True, text=True, timeout=300
        )
    else:
        return json.dumps({"status": "error", "summary": f"Unknown framework: {framework}"})

    duration = int((time.monotonic() - t0) * 1000)

    if junit_path and Path(junit_path).exists():
        passed, failed, skipped, failures = _parse_junit(junit_path)
    else:
        passed = skipped = 0
        failed = 1 if result.returncode != 0 else 0
        failures = []

    output = TestResult(
        status="pass" if failed == 0 and result.returncode == 0 else "fail",
        passed=passed,
        failed=failed,
        skipped=skipped,
        junit_path=junit_path,
        failures=failures,
        tool_versions={framework: "0.32.0" if framework == "ceedling" else "1.14"},
        duration_ms=duration,
    )
    return output.model_dump_json(indent=2)

def main() -> None:
    import asyncio
    asyncio.run(stdio_server(app))

if __name__ == "__main__":
    main()
