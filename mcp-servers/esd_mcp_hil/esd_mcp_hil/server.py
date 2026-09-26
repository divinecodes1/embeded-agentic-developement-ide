"""
esd-mcp-hil — MCP server for Hardware-in-the-Loop test execution (active from M4).

Tools:
  flash_and_test — flash firmware to target, run test suite, collect results
  get_hil_report — retrieve the latest HIL report for a workspace
  list_targets   — enumerate connected targets via probe-rs / OpenOCD

Supported probe backends: probe-rs, openocd, esptool (ESP32)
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

SERVER_NAME = "esd-mcp-hil"
SERVER_VERSION = "0.1.0"

app = MCPServer(SERVER_NAME, version=SERVER_VERSION)


# ── Schemas ───────────────────────────────────────────────────────────────────

class HilTestCase(BaseModel):
    name: str
    result: str    # "pass" | "fail" | "error" | "skip"
    duration_ms: int
    message: str


class HilResult(BaseModel):
    status: str
    target: str
    firmware: str
    flash_duration_ms: int
    test_duration_ms: int
    total: int
    passed: int
    failed: int
    skipped: int
    test_cases: list[HilTestCase]
    report_path: Optional[str]
    tool_versions: dict[str, str]


class TargetInfo(BaseModel):
    id: str
    name: str
    probe: str
    connected: bool


# ── Helpers ───────────────────────────────────────────────────────────────────

def _detect_probe_backend(target: str) -> str:
    if "esp32" in target.lower() or "esp" in target.lower():
        return "esptool"
    if shutil.which("probe-rs"):
        return "probe-rs"
    if shutil.which("openocd"):
        return "openocd"
    return "none"


def _flash_esptool(firmware: str, port: str, chip: str, timeout: int) -> tuple[int, str]:
    if not shutil.which("esptool.py"):
        return 1, "esptool.py not found in PATH"
    cmd = [
        "esptool.py", "--chip", chip, "--port", port,
        "write_flash", "0x1000", firmware,
    ]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, proc.stdout + proc.stderr


def _flash_probe_rs(firmware: str, target: str, timeout: int) -> tuple[int, str]:
    if not shutil.which("probe-rs"):
        return 1, "probe-rs not found in PATH"
    cmd = ["probe-rs", "download", "--chip", target, firmware]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    return proc.returncode, proc.stdout + proc.stderr


def _collect_serial_output(port: str, duration_s: int) -> str:
    """Attempt to read serial output from the target for test results."""
    try:
        import serial  # type: ignore[import]
        ser = serial.Serial(port, 115200, timeout=1)
        lines: list[str] = []
        end = time.monotonic() + duration_s
        while time.monotonic() < end:
            line = ser.readline().decode("utf-8", errors="replace").strip()
            if line:
                lines.append(line)
                if "PASS" in line or "FAIL" in line or "DONE" in line:
                    break
        ser.close()
        return "\n".join(lines)
    except ImportError:
        return "[pyserial not installed — install with: pip install pyserial]"
    except Exception as exc:
        return f"[serial error: {exc}]"


def _parse_unity_output(output: str) -> list[HilTestCase]:
    """Parse Unity test framework serial output to test cases."""
    import re
    cases: list[HilTestCase] = []
    for line in output.splitlines():
        m = re.match(r"(.+):(\d+):(\w+):(PASS|FAIL|IGNORE)(.*)", line)
        if m:
            cases.append(HilTestCase(
                name=f"{m.group(1)}::{m.group(3)}",
                result=m.group(4).lower(),
                duration_ms=0,
                message=m.group(5).strip() if m.group(5) else "",
            ))
    return cases


# ── Tools ─────────────────────────────────────────────────────────────────────

@app.tool()
async def flash_and_test(
    workspace: str,
    firmware_path: str,
    test_suite: str = "all",
    target: str = "esp32s3",
    port: Optional[str] = None,
    flash_timeout_s: int = 60,
    test_timeout_s: int = 120,
) -> str:
    """Flash firmware to a connected target and collect test results via serial."""
    out_dir = Path(workspace) / "evidence"
    out_dir.mkdir(parents=True, exist_ok=True)
    report_path = str(out_dir / f"hil-report-{uuid.uuid4().hex[:8]}.json")

    # Flash
    t_flash = time.monotonic()
    backend = _detect_probe_backend(target)
    if backend == "esptool":
        effective_port = port or "/dev/ttyUSB0"
        flash_rc, flash_out = _flash_esptool(firmware_path, effective_port, target, flash_timeout_s)
    elif backend == "probe-rs":
        flash_rc, flash_out = _flash_probe_rs(firmware_path, target, flash_timeout_s)
    elif backend == "none":
        return json.dumps({
            "status": "error",
            "summary": "No flash tool found. Install esptool.py or probe-rs.",
        })
    else:
        flash_rc, flash_out = 1, f"Unknown backend: {backend}"
    flash_duration = int((time.monotonic() - t_flash) * 1000)

    if flash_rc != 0:
        return HilResult(
            status="fail", target=target, firmware=firmware_path,
            flash_duration_ms=flash_duration, test_duration_ms=0,
            total=0, passed=0, failed=1, skipped=0,
            test_cases=[HilTestCase(name="flash", result="fail", duration_ms=flash_duration, message=flash_out)],
            report_path=None, tool_versions={backend: "see PATH"},
        ).model_dump_json(indent=2)

    # Collect test output
    t_test = time.monotonic()
    effective_port = port or "/dev/ttyUSB0"
    serial_out = _collect_serial_output(effective_port, test_timeout_s)
    test_duration = int((time.monotonic() - t_test) * 1000)

    cases = _parse_unity_output(serial_out)
    passed = sum(1 for c in cases if c.result == "pass")
    failed = sum(1 for c in cases if c.result == "fail")
    skipped = sum(1 for c in cases if c.result == "ignore")

    result = HilResult(
        status="pass" if failed == 0 and cases else "fail",
        target=target, firmware=firmware_path,
        flash_duration_ms=flash_duration, test_duration_ms=test_duration,
        total=len(cases), passed=passed, failed=failed, skipped=skipped,
        test_cases=cases,
        report_path=report_path,
        tool_versions={backend: "see PATH"},
    )

    Path(report_path).write_text(result.model_dump_json(indent=2))
    return result.model_dump_json(indent=2)


@app.tool()
async def get_hil_report(workspace: str) -> str:
    """Return the most recent HIL report from evidence/."""
    evidence_dir = Path(workspace) / "evidence"
    reports = sorted(evidence_dir.glob("hil-report-*.json"), key=lambda p: p.stat().st_mtime, reverse=True)
    if not reports:
        return json.dumps({"status": "not_found", "message": "No HIL reports in evidence/"})
    return reports[0].read_text()


@app.tool()
async def list_targets() -> str:
    """List connected debug targets (probe-rs list or esptool chip_id)."""
    targets: list[TargetInfo] = []

    if shutil.which("probe-rs"):
        proc = subprocess.run(["probe-rs", "list"], capture_output=True, text=True, timeout=10)
        for line in proc.stdout.splitlines():
            if line.strip() and not line.startswith("["):
                targets.append(TargetInfo(id=line.strip(), name=line.strip(), probe="probe-rs", connected=True))

    if shutil.which("esptool.py"):
        # Quick detection: check if any serial port responds
        for port in ["/dev/ttyUSB0", "/dev/ttyACM0", "COM3", "COM4"]:
            proc = subprocess.run(
                ["esptool.py", "--port", port, "chip_id"],
                capture_output=True, text=True, timeout=5,
            )
            if proc.returncode == 0:
                targets.append(TargetInfo(id=port, name="ESP32 (esptool)", probe="esptool", connected=True))

    return json.dumps([t.model_dump() for t in targets], indent=2)


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
