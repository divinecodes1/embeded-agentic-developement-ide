"""
esd-mcp-test — MCP server for unit test execution (Gate G3).

Tools:
  run_unit_tests — Ceedling or GoogleTest -> JUnit XML summary
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import re
import shutil
import subprocess
import time
import uuid
import xml.etree.ElementTree as ET
from pathlib import Path

from esd_mcp_common import MCPServer, contained_path, workspace_path
from esd_mcp_common.runtime import tool_version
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
    summary: str = ""
    details: str = ""
    passed: int
    failed: int
    skipped: int
    junit_path: str | None
    junit_paths: list[str] = []
    failures: list[Failure]
    tool_versions: dict[str, str]
    duration_ms: int


# ── Helpers ───────────────────────────────────────────────────────────────────

def _parse_junit(junit_path: str) -> tuple[int, int, int, list[Failure]]:
    try:
        text = Path(junit_path).read_text(encoding="utf-8")
        if "<!DOCTYPE" in text or "<!ENTITY" in text:
            raise ValueError("DTD and entity declarations are forbidden")
        root = ET.fromstring(text)
        if root.tag not in {"testsuite", "testsuites"}:
            raise ValueError("Not a JUnit test report")
        passed = skipped = failed = 0
        failures: list[Failure] = []
        cases = list(root.iter("testcase"))
        if not cases:
            raise ValueError("JUnit report contains no test cases")
        for tc in cases:
            errors = tc.findall("failure") + tc.findall("error")
            if errors:
                failed += 1
                for fail_el in errors:
                    failures.append(Failure(
                        test=tc.get("name", "unknown"),
                        message=fail_el.text or fail_el.get("message", ""),
                        file=tc.get("classname", "").replace(".", "/") + ".c",
                        line=0,
                    ))
            elif tc.find("skipped") is not None:
                skipped += 1
            else:
                passed += 1
        for suite in root.iter("testsuite"):
            declared = int(suite.get("failures", 0)) + int(suite.get("errors", 0))
            observed = sum(c.find("failure") is not None or c.find("error") is not None for c in suite.iter("testcase"))
            if declared > observed:
                raise ValueError("JUnit reports failures without testcase evidence")
        return passed, failed, skipped, failures
    except Exception as e:
        return 0, 1, 0, [Failure(test="parse_error", message=str(e), file="", line=0)]


def _signature(path: Path) -> tuple[int, str]:
    return path.stat().st_mtime_ns, hashlib.sha256(path.read_bytes()).hexdigest()


# ── Tools ─────────────────────────────────────────────────────────────────────

@app.tool()
async def run_unit_tests(
    workspace: str,
    module: str | None = None,
    framework: str = "ceedling",
    coverage: bool = False,
) -> str:
    """Run unit tests and return a Gate G3 result."""
    t0 = time.monotonic()
    root = workspace_path(workspace)
    if module and not re.fullmatch(r"[A-Za-z0-9_]+", module):
        raise ValueError("Invalid test module name")
    artifact_dir = contained_path(root, "build/ceedling/artifacts")
    before = {p: _signature(p) for p in artifact_dir.rglob("*.xml")} if artifact_dir.exists() else {}
    junit_candidates: list[Path] = []

    if framework == "ceedling":
        if not shutil.which("ceedling"):
            return json.dumps({"status": "error", "summary": "ceedling not found in PATH"})
        # gcov:all runs the same tests under instrumentation, so a single
        # Ceedling run produces both the JUnit report G3 reads and the .gcda
        # data G4 needs. The pipeline asks for it; a direct call keeps the
        # cheaper uninstrumented run.
        suite = "gcov" if coverage else "test"
        target = f"{suite}:{module}" if module else f"{suite}:all"
        proc = subprocess.run(
            ["ceedling", target],
            cwd=workspace, capture_output=True, text=True, timeout=300,
        )
        junit_candidates = list(artifact_dir.rglob("*.xml"))
        junit_path: str | None = str(junit_candidates[0]) if junit_candidates else None

    elif framework == "gtest":
        binary = contained_path(root, "build/tests/run_tests", must_exist=True)
        junit_path = str(contained_path(root, f"evidence/unit-{uuid.uuid4().hex}.xml"))
        Path(junit_path).parent.mkdir(parents=True, exist_ok=True)
        proc = subprocess.run(
            [str(binary), f"--gtest_output=xml:{junit_path}"],
            cwd=workspace, capture_output=True, text=True, timeout=300,
        )
        junit_candidates = [Path(junit_path)] if Path(junit_path).exists() else []
    elif framework == "ctest":
        if not shutil.which("ctest"):
            return json.dumps({"status": "error", "summary": "ctest not found in PATH"})
        junit_path = str(contained_path(root, f"evidence/unit-{uuid.uuid4().hex}.xml"))
        Path(junit_path).parent.mkdir(parents=True, exist_ok=True)
        build = contained_path(root, "build/host", must_exist=True)
        proc = subprocess.run(["ctest", "--test-dir", str(build), "--label-regex", "unit",
                               "--output-on-failure", "--no-tests=error", "--output-junit", junit_path],
                              cwd=workspace, capture_output=True, text=True, timeout=300)
        junit_candidates = [Path(junit_path)] if Path(junit_path).exists() else []
    else:
        return json.dumps({"status": "error", "summary": f"Unknown framework: {framework}"})

    duration = int((time.monotonic() - t0) * 1000)

    fresh = [p for p in junit_candidates if p.is_file() and (p not in before or _signature(p) != before[p])]
    passed = failed = skipped = 0
    failures = []
    for path in fresh:
        contained_path(root, path, must_exist=True)
        p, f, s, details = _parse_junit(str(path))
        passed += p
        failed += f
        skipped += s
        failures.extend(details)
    if not fresh:
        failures.append(Failure(test="missing_evidence", message="No fresh JUnit report produced", file="", line=0))

    return TestResult(
        status="pass" if fresh and passed > 0 and failed == 0 and proc.returncode == 0 else "fail",
        summary=f"{passed} passed, {failed} failed, {skipped} skipped; {len(fresh)} fresh JUnit reports",
        details=(proc.stdout + proc.stderr)[-16000:],
        passed=passed, failed=failed, skipped=skipped,
        junit_path=str(fresh[0]) if fresh else None, junit_paths=[str(p) for p in fresh], failures=failures,
        tool_versions={framework: tool_version(framework) if framework != "gtest" else "reported by binary"},
        duration_ms=duration,
    ).model_dump_json(indent=2)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
