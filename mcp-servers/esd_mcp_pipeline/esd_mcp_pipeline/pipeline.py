"""One deterministic gate sequence for every product; no self-approval."""
from __future__ import annotations

import asyncio
import json
import os
import sys
import time
import uuid
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from esd_mcp_common import contained_path, workspace_path, write_evidence
from esd_mcp_common.runtime import provenance, source_hash
from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

PROFILES = {"M1": ["G1", "G2", "G3", "G4"], "M3": ["G1", "G2", "G3", "G4", "G5", "G7"],
            "full": ["G1", "G2", "G3", "G4", "G5", "G6", "G7"]}
GATES = [(g, g) for g in PROFILES["full"]]


def _exception_summary(exc: BaseException) -> str:
    """Preserve the actionable child-process error from an ExceptionGroup."""
    nested = getattr(exc, "exceptions", None)
    if nested:
        return "; ".join(_exception_summary(item) for item in nested)
    return f"{type(exc).__name__}: {exc}"


@dataclass
class PipelineResult:
    workspace: str
    status: str
    gates: dict
    provenance_path: str
    duration_ms: int
    profile: str
    source_hash: str
    timestamp: str


async def call_tool(module: str, name: str, arguments: dict) -> dict:
    # The repository is a source checkout during development and its MCP
    # servers are not necessarily installed as editable distributions.  Give
    # each child the package roots explicitly so the same launcher works in
    # CI, local checkouts, and the toolchain image.
    package_root = Path(__file__).resolve().parents[2]
    python_roots = [
        str(package_root / module),
        str(package_root / "esd_mcp_common"),
        str(package_root / "esd_mcp_pipeline"),
    ]
    params = StdioServerParameters(command=sys.executable, args=["-B", "-m", module+".server"],
                                   env={**os.environ,
                                        "PYTHONPATH": os.pathsep.join([*python_roots, os.environ.get("PYTHONPATH", "")]),
                                        "PYTHONIOENCODING": "utf-8",
                                        "PYTHONDONTWRITEBYTECODE": "1"})
    try:
        async with asyncio.timeout(360):
            async with stdio_client(params) as (read, write):
                async with ClientSession(read, write) as client:
                    await client.initialize()
                    result = await client.call_tool(name, arguments)
                    if getattr(result, "is_error", getattr(result, "isError", False)):
                        return {"status": "error", "summary": str(result.content)}
                    text = "\n".join(c.text for c in result.content if c.type == "text")
                    data = json.loads(text)
                    if not isinstance(data, dict) or data.get("status") not in {"pass", "fail", "error", "pending", "skipped"}:
                        return {"status": "error", "summary": "Tool returned an invalid gate status"}
                    return data
    except BaseException as exc:
        return {"status": "error", "summary": _exception_summary(exc)}


def load_config(root: Path) -> dict:
    path = contained_path(root, ".esd-ai.json")
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(".esd-ai.json must contain an object")
    if set(data)-{"gates", "profile", "maxRetries"}:
        raise ValueError("Unknown .esd-ai.json configuration fields")
    return data


async def execute_gate(gid: str, workspace: str, config: dict, profile: str) -> dict:
    root = workspace_path(workspace)
    args = {**config.get(gid, {}), "workspace": str(root)}
    async def call(module, tool, extra=None):
        return await call_tool(module, tool, {**args, **(extra or {}), "workspace": str(root)})
    if gid == "G1":
        preset = args.get("preset", "host-test")
        configured = await call_tool("esd_mcp_build", "configure", {"workspace": str(root), "preset": preset})
        if configured["status"] != "pass":
            return configured
        return await call_tool("esd_mcp_build", "build", {"workspace": str(root), "preset": preset})
    if gid == "G2":
        files = args.get("files") or [str(p.relative_to(root)) for p in sorted((root/"src").rglob("*.c"))]
        misra = await call_tool("esd_mcp_analyze", "misra_check", {"workspace": str(root), "files": files,
                                 "baseline_path": args.get("baseline_path"),
                                 "includes": args.get("includes"), "suppress": args.get("suppress")})
        if misra["status"] != "pass":
            return misra
        tidy = await call_tool("esd_mcp_analyze", "clang_tidy", {"workspace": str(root), "files": files,
                                "compile_commands": args.get("compile_commands", "build/host")})
        return {**tidy, "analysis": {"misra": misra, "clang_tidy": tidy}}
    if gid == "G3":
        # Instrumented by default so G4 has fresh coverage data without a
        # separate ceedling run; .esd-ai.json may set G3.coverage false.
        return await call("esd_mcp_test", "run_unit_tests",
                          {"coverage": args.get("coverage", True)})
    if gid == "G4":
        return await call("esd_mcp_coverage", "report")
    if gid == "G5":
        harnesses = args.get("harnesses") or [str(p.relative_to(root)) for p in sorted((root/"tests/contracts").glob("*.c"))]
        if not harnesses:
            return {"status": "fail", "summary": "No contract harnesses configured; G5 has no proof evidence"}
        return await call("esd_mcp_analyze", "check_contracts", {"harnesses": harnesses})
    if gid == "G6":
        if not args.get("scenario"):
            return {"status": "fail", "summary": "G6 requires an explicit simulation scenario"}
        return await call("esd_mcp_sim", "run_simulation")
    if gid == "G7":
        required = ["R1", "R2", "R3", "R4"] if profile != "full" else [f"R{i}" for i in range(1, 8)]
        return await call("esd_mcp_trace", "gap_report", {"rules": required})
    raise ValueError(f"Unknown gate {gid}")


async def run_pipeline(workspace: str, active_gates: list[str] | None = None,
                       gate_config: dict | None = None, stop_on_failure: bool = True,
                       profile: str = "M1") -> PipelineResult:
    root = workspace_path(workspace)
    if profile not in PROFILES:
        raise ValueError("Unknown milestone profile")
    active = active_gates if active_gates is not None else PROFILES[profile]
    if not active or len(active) != len(set(active)) or set(active)-set(PROFILES["full"]):
        raise ValueError("Select a nonempty set of known gates")
    config = gate_config if gate_config is not None else load_config(root).get("gates", {})
    if set(config)-set(PROFILES["full"]):
        raise ValueError("Configuration contains unknown gates")
    initial_hash = source_hash(root)
    started = time.monotonic()
    results = {}
    stopped = False
    for gid in PROFILES["full"]:
        if gid not in active:
            continue
        if stopped:
            results[gid] = {"status": "skipped", "summary": "Earlier required gate failed"}
            continue
        results[gid] = await execute_gate(gid, str(root), config, profile)
        stopped = stop_on_failure and results[gid].get("status") != "pass"
    unchanged = source_hash(root) == initial_hash
    passed = unchanged and bool(results) and all(r.get("status") == "pass" for r in results.values())
    # A subset can pass, but must never be called a complete profile or qualified release.
    complete = set(active) == set(PROFILES[profile])
    status = "pass" if passed and complete else ("partial" if passed else "fail")
    if not unchanged:
        results["source_integrity"] = {"status": "fail", "summary": "Inputs changed during verification; rerun gates"}
    result = PipelineResult(str(root), status, results, "evidence/provenance.jsonl",
                            int((time.monotonic()-started)*1000), profile, initial_hash,
                            datetime.now(UTC).isoformat())
    snapshot = write_evidence(root, f"pipeline-{uuid.uuid4().hex}.json", asdict(result))
    write_evidence(root, "pipeline-latest.json", asdict(result))
    provenance(root, "esd-mcp-pipeline:run_gates", {"profile": profile, "gates": active, "config": config,
               "sourceHash": initial_hash}, "pass" if status == "pass" else "fail", snapshot.relative_to(root).as_posix())
    return result


def cli() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="ESD deterministic milestone gate pipeline")
    parser.add_argument("command", choices=["run", "status"])
    parser.add_argument("--workspace", required=True)
    parser.add_argument("--profile", choices=list(PROFILES), default="M1")
    parser.add_argument("--gates", nargs="+")
    parser.add_argument("--keep-going", action="store_true")
    args = parser.parse_args()
    if args.command == "status":
        path = contained_path(workspace_path(args.workspace), "evidence/pipeline-latest.json", must_exist=True)
        print(path.read_text(encoding="utf-8"))
        return
    result = asyncio.run(run_pipeline(args.workspace, args.gates, stop_on_failure=not args.keep_going, profile=args.profile))
    print(json.dumps(asdict(result), indent=2))
    raise SystemExit(0 if result.status == "pass" else 1)
