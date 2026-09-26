"""
ESD AI Orchestrator — Gate pipeline runner (G1-G7).

Drives the full ASPICE V-model gate sequence for a workspace.
Each gate calls the appropriate MCP server tool via subprocess JSON-RPC,
aggregates results, and writes a provenance JSONL record.

Usage:
    python -m orchestrator.pipeline run --workspace /path/to/project
    python -m orchestrator.pipeline status --workspace /path/to/project
"""
from __future__ import annotations

import asyncio
import hashlib
import json
import os
import sys
import time
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Optional

# ── Gate definitions ──────────────────────────────────────────────────────────

GATES = [
    ("G1", "build",    "esd_mcp_build",    "build"),
    ("G2", "misra",    "esd_mcp_analyze",  "misra_check"),
    ("G3", "unit",     "esd_mcp_test",     "run_unit_tests"),
    ("G4", "coverage", "esd_mcp_coverage", "report"),
    ("G5", "design",   None,               None),       # design review — no MCP call
    ("G6", "sim",      "esd_mcp_sim",      "run_simulation"),
    ("G7", "trace",    "esd_mcp_trace",    "gap_report"),
]


# ── Provenance ────────────────────────────────────────────────────────────────

@dataclass
class ProvenanceRecord:
    record_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = field(default_factory=lambda: time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    agent: str = "orchestrator"
    model: str = os.environ.get("ESD_MODEL", "claude-sonnet-4-6")
    model_version: str = "0.1.0"
    tool: str = ""
    tool_version: str = ""
    input_hash: str = ""
    result_status: str = ""
    evidence_path: str = ""
    commit_sha: str = ""
    gate_results: dict = field(default_factory=dict)


def _compute_hash(workspace: str) -> str:
    h = hashlib.sha256()
    for p in sorted(Path(workspace).glob("src/**/*")):
        if p.is_file():
            h.update(p.read_bytes())
    return h.hexdigest()[:16]


def _write_provenance(workspace: str, record: ProvenanceRecord) -> str:
    evidence_dir = Path(workspace) / "evidence"
    evidence_dir.mkdir(parents=True, exist_ok=True)
    path = evidence_dir / f"provenance-{record.record_id[:8]}.jsonl"
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(asdict(record)) + "\n")
    return str(path)


# ── MCP tool invocation ───────────────────────────────────────────────────────

async def _call_mcp_tool(server_module: str, tool_name: str, args: dict) -> dict:
    """
    Import the server module and call the registered tool function directly.
    In production this would go over stdio JSON-RPC; for the orchestrator we
    import directly to avoid spawning a subprocess per call.
    """
    import importlib
    try:
        module = importlib.import_module(f"{server_module}.server")
        fn = getattr(module, tool_name)
        result_json = await fn(**args)
        return json.loads(result_json)
    except Exception as exc:
        return {"status": "error", "summary": str(exc)}


# ── Gate runners ──────────────────────────────────────────────────────────────

async def _run_gate(gate_id: str, gate_name: str, server: Optional[str],
                    tool: Optional[str], workspace: str, config: dict) -> dict:
    if server is None:
        # G5 design review — check all DD items have status "approved"
        return await _design_review_gate(workspace)

    args = {**config.get(gate_id, {}), "workspace": workspace}
    result = await _call_mcp_tool(server, tool, args)
    return result


async def _design_review_gate(workspace: str) -> dict:
    """G5: verify all DD_ needs have status 'approved'."""
    from esd_mcp_reqs.server import parse_needs
    graph_json = await parse_needs(workspace)
    graph = json.loads(graph_json)
    dd_items = [n for n in graph.get("needs", []) if n["type"] == "DD"]
    unapproved = [n["id"] for n in dd_items if n.get("status", "proposed") != "approved"]
    return {
        "status": "pass" if not unapproved else "fail",
        "summary": f"{len(dd_items)} DD items, {len(unapproved)} not approved",
        "unapproved": unapproved,
        "dd_coverage_pct": (
            round((len(dd_items) - len(unapproved)) / len(dd_items) * 100, 1)
            if dd_items else 0.0
        ),
    }


# ── Pipeline ──────────────────────────────────────────────────────────────────

@dataclass
class PipelineResult:
    workspace: str
    status: str          # "qualified" | "not_qualified" | "partial"
    gates: dict          # gate_id -> result dict
    provenance_path: str
    duration_ms: int


async def run_pipeline(
    workspace: str,
    active_gates: Optional[list[str]] = None,
    gate_config: Optional[dict] = None,
    stop_on_failure: bool = False,
) -> PipelineResult:
    """
    Execute the gate pipeline G1-G7 for the given workspace.

    Args:
        workspace:        Project root directory.
        active_gates:     Subset of gate IDs to run (default: all).
        gate_config:      Per-gate extra arguments, keyed by gate ID.
        stop_on_failure:  If True, abort after the first failing gate.
    """
    config = gate_config or {}
    active = set(active_gates) if active_gates else {g[0] for g in GATES}
    provenance = ProvenanceRecord(
        tool="pipeline", input_hash=_compute_hash(workspace),
    )

    t0 = time.monotonic()
    gate_results: dict = {}
    all_passed = True

    for gate_id, gate_name, server, tool in GATES:
        if gate_id not in active:
            continue
        print(f"  [{gate_id}] {gate_name} …", flush=True)
        result = await _run_gate(gate_id, gate_name, server, tool, workspace, config)
        gate_results[gate_id] = result
        status = result.get("status", "error")
        passed = status == "pass"
        symbol = "✓" if passed else "✗"
        print(f"  [{gate_id}] {symbol} {status}", flush=True)
        if not passed:
            all_passed = False
            if stop_on_failure:
                break

    duration = int((time.monotonic() - t0) * 1000)
    provenance.gate_results = gate_results
    provenance.result_status = "pass" if all_passed else "fail"
    provenance_path = _write_provenance(workspace, provenance)

    return PipelineResult(
        workspace=workspace,
        status="qualified" if all_passed else "not_qualified",
        gates=gate_results,
        provenance_path=provenance_path,
        duration_ms=duration,
    )


# ── CLI ───────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="ESD AI Gate Pipeline")
    sub = parser.add_subparsers(dest="cmd")

    run_p = sub.add_parser("run", help="Run the gate pipeline")
    run_p.add_argument("--workspace", required=True)
    run_p.add_argument("--gates", nargs="+", help="Specific gate IDs to run")
    run_p.add_argument("--stop-on-failure", action="store_true")

    status_p = sub.add_parser("status", help="Show last pipeline status")
    status_p.add_argument("--workspace", required=True)

    args = parser.parse_args()

    if args.cmd == "run":
        result = asyncio.run(run_pipeline(
            workspace=args.workspace,
            active_gates=args.gates,
            stop_on_failure=args.stop_on_failure,
        ))
        print(json.dumps({
            "status": result.status,
            "duration_ms": result.duration_ms,
            "provenance": result.provenance_path,
            "gates": {gid: r.get("status", "?") for gid, r in result.gates.items()},
        }, indent=2))
        sys.exit(0 if result.status == "qualified" else 1)

    elif args.cmd == "status":
        evidence_dir = Path(args.workspace) / "evidence"
        reports = sorted(evidence_dir.glob("provenance-*.jsonl"), reverse=True)
        if not reports:
            print("No pipeline runs found.")
        else:
            print(reports[0].read_text())

    else:
        parser.print_help()


if __name__ == "__main__":
    _cli()
