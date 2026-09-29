"""
esd-mcp-analyze — MCP server for static analysis (Gate G2).

Tools:
  misra_check — cppcheck + MISRA C:2012 addon -> SARIF
  clang_tidy  — clang-tidy -> SARIF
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
from pathlib import Path

from esd_mcp_common import MCPServer, contained_path, workspace_path, write_evidence
from esd_mcp_common.runtime import tool_version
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
    summary: str = ""
    details: str = ""
    new_findings: int
    total_findings: int
    sarif_path: str | None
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
    return str(write_evidence(workspace_path(workspace), f"sarif-{uuid.uuid4().hex}.json", sarif))


def _sources(workspace: str, files: list[str]) -> list[str]:
    root = workspace_path(workspace)
    if not files or len(files) > 1000:
        raise ValueError("Supply between 1 and 1000 source files")
    paths = [contained_path(root, f, must_exist=True) for f in files]
    if any(not p.is_file() or p.suffix not in {".c", ".h", ".cpp", ".hpp"} for p in paths):
        raise ValueError("Only C/C++ source or headers may be analyzed")
    return [str(p) for p in paths]


def _include_flags(root: Path, includes: list[str] | None) -> list[str]:
    """Validate workspace-relative header search paths into -I flags.

    Entries are directories inside the workspace, never raw compiler options:
    an analyzer that cannot resolve a project header reports configuration
    errors that are indistinguishable from real defects.
    """
    if includes is not None and len(includes) > 32:
        raise ValueError("Supply at most 32 include directories")
    flags: list[str] = []
    for entry in includes or []:
        directory = contained_path(root, entry, must_exist=True)
        if not directory.is_dir():
            raise ValueError(f"Include path is not a directory: {entry}")
        flags += ["-I", str(directory)]
    return flags


def _fingerprint(finding: Finding) -> str:
    return hashlib.sha256(json.dumps([finding.file.replace("\\", "/"), finding.line,
                                     finding.rule, finding.message]).encode()).hexdigest()


def _baseline(workspace: str, path: str | None) -> set[str]:
    if not path:
        return set()
    root = workspace_path(workspace)
    data = json.loads(contained_path(root, path, must_exist=True).read_text(encoding="utf-8"))
    if data.get("decision") != "approved" or not data.get("reviewer") or not data.get("commitSha"):
        raise ValueError("Baseline must identify its human reviewer, approval and commit")
    values = data.get("fingerprints")
    if not isinstance(values, list) or any(not re.fullmatch(r"[a-f0-9]{64}", str(f)) for f in values):
        raise ValueError("Invalid baseline finding fingerprints")
    return set(values)


# ── Tools ─────────────────────────────────────────────────────────────────────

@app.tool()
async def misra_check(
    files: list[str],
    workspace: str,
    ruleset: str = "misra-c-2012",
    baseline_path: str | None = None,
    includes: list[str] | None = None,
    suppress: list[str] | None = None,
) -> str:
    """Run cppcheck with MISRA C:2012 and return SARIF (Gate G2)."""
    if not shutil.which("cppcheck"):
        return json.dumps({"status": "error", "summary": "cppcheck not found in PATH"})
    if ruleset not in {"misra-c-2012", "cppcheck"}:
        raise ValueError("Unsupported analysis ruleset")
    files = _sources(workspace, files)
    include_flags = _include_flags(workspace_path(workspace), includes)
    # Suppressions are explicit, reviewable checker ids declared by the project.
    # They exist so that diagnostics about the ANALYZER's own configuration do
    # not have to be laundered through a human-approved defect baseline.
    for checker in suppress or []:
        if not re.fullmatch(r"[A-Za-z0-9_.\-]{1,64}", checker):
            raise ValueError(f"Invalid cppcheck suppression id: {checker}")
    suppress_flags = [f"--suppress={c}" for c in (suppress or [])]
    baseline = _baseline(workspace, baseline_path)
    version = tool_version("cppcheck")
    t0 = time.monotonic()
    cmd = [
        "cppcheck", "--enable=all", "--error-exitcode=1",
        "--template={file}:{line}:{severity}:{id}:{message}",
        "--language=c", "--std=c11",
    ]
    if ruleset == "misra-c-2012":
        cmd.append("--addon=misra")
    cmd.extend(include_flags)
    cmd.extend(suppress_flags)
    cmd.extend(files)
    result = subprocess.run(cmd, cwd=workspace, capture_output=True, text=True, timeout=120)
    duration = int((time.monotonic() - t0) * 1000)

    findings: list[Finding] = []
    for line in (result.stdout + result.stderr).splitlines():
        match = re.match(r"^(.*):(\d+):(\w+):([^:]+):(.*)$", line)
        if match:
            parts = match.groups()
            try:
                findings.append(Finding(
                    file=parts[0], line=int(parts[1]),
                    severity=parts[2], rule=parts[3], message=parts[4].strip(),
                ))
            except (ValueError, IndexError):
                pass

    for finding in findings:
        try:
            finding.file = Path(finding.file).resolve().relative_to(workspace_path(workspace)).as_posix()
        except ValueError:
            finding.file = finding.file.replace("\\", "/")
    new_findings = [f for f in findings if _fingerprint(f) not in baseline]
    tool_failed = result.returncode != 0 and not (result.returncode == 1 and findings)
    sarif = _build_sarif(findings, "cppcheck", version)
    sarif["runs"][0]["invocations"] = [{"executionSuccessful": not tool_failed}]
    for raw, finding in zip(sarif["runs"][0]["results"], findings):
        raw["partialFingerprints"] = {"esd/v1": _fingerprint(finding)}
    sarif_path = _save_sarif(sarif, workspace)

    return AnalysisResult(
        status="error" if tool_failed else ("fail" if new_findings else "pass"),
        summary=f"cppcheck: {len(new_findings)} new findings; exit {result.returncode}",
        details=(result.stdout + result.stderr)[-16000:],
        new_findings=len(new_findings), total_findings=len(findings),
        sarif_path=sarif_path, findings=findings,
        tool_versions={"cppcheck": version}, duration_ms=duration,
    ).model_dump_json(indent=2)


@app.tool()
async def clang_tidy(
    files: list[str],
    workspace: str,
    compile_commands: str | None = None,
) -> str:
    """Run clang-tidy and return SARIF (Gate G2)."""
    if not shutil.which("clang-tidy"):
        return json.dumps({"status": "error", "summary": "clang-tidy not found in PATH"})
    files = _sources(workspace, files)
    root = workspace_path(workspace)
    database = contained_path(root, compile_commands or "build/host", must_exist=True)
    if database.is_file():
        database = database.parent
    contained_path(root, database / "compile_commands.json", must_exist=True)
    version = tool_version("clang-tidy")
    t0 = time.monotonic()
    cmd = ["clang-tidy"]
    cmd += ["-p", str(database)]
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

    sarif = _build_sarif(findings, "clang-tidy", version)
    sarif_path = _save_sarif(sarif, workspace)

    return AnalysisResult(
        status="error" if result.returncode != 0 and not findings else ("fail" if findings else "pass"),
        summary=f"clang-tidy: {len(findings)} findings; exit {result.returncode}",
        details=(result.stdout + result.stderr)[-16000:],
        new_findings=len(findings), total_findings=len(findings),
        sarif_path=sarif_path, findings=findings,
        tool_versions={"clang-tidy": version}, duration_ms=duration,
    ).model_dump_json(indent=2)


@app.tool()
async def check_contracts(workspace: str, harnesses: list[str], unwind: int = 32,
                          timeout_s: int = 120, includes: list[str] | None = None) -> str:
    """Prove C harness contracts using CBMC; unwinding assertions prevent partial proofs."""
    root = workspace_path(workspace)
    if not 1 <= unwind <= 1000 or not 1 <= timeout_s <= 600:
        raise ValueError("Invalid proof bounds")
    paths = _sources(workspace, harnesses)
    include_dirs = _include_flags(root, includes)
    if not shutil.which("cbmc"):
        return json.dumps({"status": "error", "summary": "CBMC required for G5; no proof performed"})
    start = time.monotonic()
    proofs = []
    for harness in paths:
        command = ["cbmc", harness, *include_dirs,
                   "--bounds-check", "--pointer-check", "--signed-overflow-check",
                   "--unwinding-assertions", "--unwind", str(unwind), "--json-ui"]
        proc = subprocess.run(command, cwd=root, capture_output=True, text=True, timeout=timeout_s)
        messages = json.loads(proc.stdout)
        checks = [c for message in messages if isinstance(message, dict) for c in message.get("result", [])]
        passed = proc.returncode == 0 and bool(checks) and all(c.get("status") == "SUCCESS" for c in checks)
        proofs.append({"harness": str(Path(harness).relative_to(root)), "status": "pass" if passed else "fail",
                       "exit_code": proc.returncode, "checks": checks, "stderr": proc.stderr[-8000:]})
    evidence = write_evidence(root, f"contracts-{uuid.uuid4().hex}.json", {"unwind": unwind, "proofs": proofs})
    return json.dumps({"status": "pass" if proofs and all(p["status"] == "pass" for p in proofs) else "fail",
                       "summary": f"CBMC: {sum(p['status']=='pass' for p in proofs)}/{len(proofs)} harnesses proved",
                       "evidence_path": str(evidence), "duration_ms": int((time.monotonic()-start)*1000),
                       "tool_versions": {"cbmc": tool_version("cbmc")}, "proofs": proofs})


# ── Entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    asyncio.run(app.run_stdio_async())


if __name__ == "__main__":
    main()
