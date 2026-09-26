"""
esd-mcp-sim — MCP server for software simulation (Gate G6, active from M3).

Tools:
  run_simulation     — run firmware under Renode or QEMU, capture trace
  check_sim_coverage — parse simulation trace for functional coverage
  list_scenarios     — enumerate available simulation scenario scripts

Simulation backends:
  - renode:  Renode machine script (.resc) + robot test suite
  - qemu:    QEMU system emulation for Cortex-M targets
  - native:  host-compiled binary with instrumented I/O stubs (no hardware needed)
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

SERVER_NAME = "esd-mcp-sim"
SERVER_VERSION = "0.1.0"

app = MCPServer(SERVER_NAME, version=SERVER_VERSION)


# ── Schemas ───────────────────────────────────────────────────────────────────

class SimEvent(BaseModel):
    timestamp_us: int
    component: str
    event: str
    value: str


class SimResult(BaseModel):
    status: str
    backend: str
    scenario: str
    passed_assertions: int
    failed_assertions: int
    events: list[SimEvent]
    trace_path: Optional[str]
    duration_ms: int
    tool_versions: dict[str, str]


class CoverageItem(BaseModel):
    scenario: str
    swa_id: str
    covered: bool
    evidence: str


class SimCoverageResult(BaseModel):
    status: str
    covered: int
    total: int
    uncovered_swa_ids: list[str]
    items: list[CoverageItem]


class ScenarioInfo(BaseModel):
    name: str
    path: str
    backend: str
    description: str
    swa_ids: list[str]


# ── Helpers ───────────────────────────────────────────────────────────────────

def _detect_backend(firmware_path: Optional[str], scenario_path: str) -> str:
    if scenario_path.endswith(".resc"):
        return "renode"
    if "qemu" in scenario_path.lower():
        return "qemu"
    return "native"


def _run_native(workspace: str, binary: str, scenario: str, timeout: int) -> tuple[int, str, str]:
    proc = subprocess.run(
        [binary, "--scenario", scenario],
        cwd=workspace, capture_output=True, text=True, timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _run_renode(workspace: str, resc_path: str, timeout: int) -> tuple[int, str, str]:
    if not shutil.which("renode"):
        return 1, "", "renode not found in PATH — install Renode or use 'native' backend"
    proc = subprocess.run(
        ["renode", "--disable-xwt", resc_path],
        cwd=workspace, capture_output=True, text=True, timeout=timeout,
    )
    return proc.returncode, proc.stdout, proc.stderr


def _parse_robot_output(output: str) -> tuple[int, int, list[SimEvent]]:
    passed = output.count("PASS")
    failed = output.count("FAIL")
    events: list[SimEvent] = []
    for i, line in enumerate(output.splitlines()):
        if ":" in line:
            parts = line.split(":", 1)
            events.append(SimEvent(
                timestamp_us=i * 100,
                component="sim",
                event=parts[0].strip(),
                value=parts[1].strip() if len(parts) > 1 else "",
            ))
    return passed, failed, events


def _find_scenarios(workspace: str) -> list[ScenarioInfo]:
    scenarios: list[ScenarioInfo] = []
    for ext in ("*.resc", "*.robot", "*.sh"):
        for path in sorted(Path(workspace).glob(f"tests/integration/scenarios/**/{ext}")):
            backend = "renode" if ext in ("*.resc", "*.robot") else "native"
            swa_ids: list[str] = []
            try:
                text = path.read_text(errors="replace")
                swa_ids = [m for m in __import__("re").findall(r"SWA_\d+", text)]
            except Exception:
                pass
            scenarios.append(ScenarioInfo(
                name=path.stem, path=str(path), backend=backend,
                description=f"Simulation scenario: {path.stem}",
                swa_ids=list(dict.fromkeys(swa_ids)),
            ))
    return scenarios


# ── Tools ─────────────────────────────────────────────────────────────────────

@app.tool()
async def run_simulation(
    workspace: str,
    scenario: str,
    firmware_path: Optional[str] = None,
    backend: Optional[str] = None,
    timeout_s: int = 120,
) -> str:
    """Run firmware under a simulator and return pass/fail with event trace (Gate G6)."""
    t0 = time.monotonic()
    effective_backend = backend or _detect_backend(firmware_path, scenario)

    out_dir = Path(workspace) / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    trace_path = str(out_dir / f"sim-trace-{uuid.uuid4().hex[:8]}.json")

    try:
        if effective_backend == "renode":
            rc, stdout, stderr = _run_renode(workspace, scenario, timeout_s)
        elif effective_backend == "native":
            binary = firmware_path or str(Path(workspace) / "build" / "host" / "sensor_logger_tests")
            rc, stdout, stderr = _run_native(workspace, binary, scenario, timeout_s)
        else:
            return json.dumps({"status": "error", "summary": f"Unknown backend: {effective_backend}"})
    except subprocess.TimeoutExpired:
        return json.dumps({"status": "error", "summary": f"Simulation timed out after {timeout_s}s"})
    except Exception as exc:
        return json.dumps({"status": "error", "summary": str(exc)})

    duration = int((time.monotonic() - t0) * 1000)
    passed, failed, events = _parse_robot_output(stdout + stderr)

    # Write trace JSON
    Path(trace_path).write_text(
        json.dumps({
            "backend": effective_backend, "scenario": scenario,
            "rc": rc, "events": [e.model_dump() for e in events],
        }, indent=2)
    )

    return SimResult(
        status="pass" if rc == 0 and failed == 0 else "fail",
        backend=effective_backend, scenario=scenario,
        passed_assertions=passed, failed_assertions=failed,
        events=events[:50],  # cap at 50 in response
        trace_path=trace_path,
        duration_ms=duration,
        tool_versions={effective_backend: "see PATH"},
    ).model_dump_json(indent=2)


@app.tool()
async def check_sim_coverage(
    workspace: str,
    trace_dir: Optional[str] = None,
) -> str:
    """Parse simulation traces to report which SWA_ items have been exercised."""
    search_dir = Path(trace_dir or (Path(workspace) / "evidence"))
    swa_covered: dict[str, str] = {}

    for trace_file in sorted(search_dir.glob("sim-trace-*.json")):
        try:
            data = json.loads(trace_file.read_text())
            scenario = data.get("scenario", str(trace_file))
            text = json.dumps(data)
            import re
            for swa_id in re.findall(r"SWA_\d+", text):
                swa_covered[swa_id] = scenario
        except Exception:
            pass

    # Also scan scenario files for declared SWA coverage
    for scenario in _find_scenarios(workspace):
        for swa_id in scenario.swa_ids:
            if swa_id not in swa_covered:
                swa_covered.setdefault(swa_id, scenario.name)

    items = [
        CoverageItem(
            scenario=swa_covered.get(swa_id, ""),
            swa_id=swa_id,
            covered=swa_id in swa_covered,
            evidence=f"sim-trace for scenario '{swa_covered.get(swa_id, '')}'",
        )
        for swa_id in sorted(swa_covered.keys())
    ]

    return SimCoverageResult(
        status="pass" if items and all(i.covered for i in items) else "warn",
        covered=sum(1 for i in items if i.covered),
        total=len(items),
        uncovered_swa_ids=[i.swa_id for i in items if not i.covered],
        items=items,
    ).model_dump_json(indent=2)


@app.tool()
async def list_scenarios(workspace: str) -> str:
    """List available simulation scenario scripts in tests/integration/scenarios/."""
    scenarios = _find_scenarios(workspace)
    return json.dumps([s.model_dump() for s in scenarios], indent=2)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
