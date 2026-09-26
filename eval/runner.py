"""
ESD AI Eval Framework — agent quality evaluation runner.

Measures how well each ESD AI agent performs its task against
golden reference workspaces. Each eval case specifies:
  - The agent/tool to invoke
  - The input workspace (or a factory that creates one)
  - Expected output assertions

Usage:
    python -m eval.runner run --suite all
    python -m eval.runner run --suite requirements
    python -m eval.runner report --last
"""
from __future__ import annotations

import asyncio
import json
import sys
import time
import traceback
import tempfile
import uuid
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Callable, Awaitable, Optional

# ── Case definition ───────────────────────────────────────────────────────────

@dataclass
class EvalCase:
    id: str
    suite: str
    description: str
    fn: Callable[[str], Awaitable[dict]]  # fn(workspace) -> result dict

    def __post_init__(self) -> None:
        pass


@dataclass
class EvalResult:
    case_id: str
    status: str           # "pass" | "fail" | "error"
    score: float          # 0.0 – 1.0
    details: str
    duration_ms: int
    assertions: list[dict] = field(default_factory=list)


# ── Assertion helpers ─────────────────────────────────────────────────────────

def assert_field(result: dict, key: str, expected=None) -> dict:
    ok = key in result
    if ok and expected is not None:
        ok = result[key] == expected
    return {"assertion": f"field '{key}' {'==' + repr(expected) if expected is not None else 'exists'}", "ok": ok}


def assert_status_pass(result: dict) -> dict:
    ok = result.get("status") == "pass"
    return {"assertion": "status == 'pass'", "ok": ok, "got": result.get("status")}


def assert_contains(result: dict, key: str, value) -> dict:
    items = result.get(key, [])
    ok = value in items
    return {"assertion": f"'{value}' in {key}", "ok": ok}


# ── Eval suites ───────────────────────────────────────────────────────────────

async def _eval_reqs_parse_empty(ws: str) -> dict:
    from esd_mcp_reqs.server import parse_needs
    raw = await parse_needs(workspace=ws)
    result = json.loads(raw)
    assertions = [
        assert_field(result, "needs"),
        assert_field(result, "total"),
        {"assertion": "total == 0", "ok": result.get("total") == 0},
    ]
    score = sum(1 for a in assertions if a["ok"]) / len(assertions)
    return {"status": "pass" if score == 1.0 else "fail", "score": score, "assertions": assertions}


async def _eval_reqs_create_swrq(ws: str) -> dict:
    from esd_mcp_reqs.server import create_need, parse_needs
    await create_need(workspace=ws, need_type="SWRQ",
                      title="The system SHALL log at 100 Hz",
                      description="Evaluation test requirement.", status="proposed")
    raw = await parse_needs(workspace=ws)
    result = json.loads(raw)
    swrq_count = result.get("by_type", {}).get("SWRQ", 0)
    assertions = [
        {"assertion": "SWRQ_001 created", "ok": swrq_count >= 1},
        assert_field(result, "total"),
        {"assertion": "total >= 1", "ok": result.get("total", 0) >= 1},
    ]
    score = sum(1 for a in assertions if a["ok"]) / len(assertions)
    return {"status": "pass" if score == 1.0 else "fail", "score": score, "assertions": assertions}


async def _eval_trace_gap_report_no_needs(ws: str) -> dict:
    from esd_mcp_trace.server import gap_report
    raw = await gap_report(workspace=ws)
    result = json.loads(raw)
    assertions = [
        assert_field(result, "violations"),
        assert_field(result, "status"),
        {"assertion": "has R0 violation (no needs.json)", "ok": any(
            v.get("rule") == "R0" for v in result.get("violations", [])
        )},
    ]
    score = sum(1 for a in assertions if a["ok"]) / len(assertions)
    return {"status": "pass" if score >= 0.67 else "fail", "score": score, "assertions": assertions}


async def _eval_build_schema(ws: str) -> dict:
    from unittest.mock import patch, MagicMock
    from esd_mcp_build.server import configure
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="Done", stderr="")
        raw = await configure(workspace=ws, preset="host-test")
    result = json.loads(raw)
    assertions = [
        assert_status_pass(result),
        assert_field(result, "duration_ms"),
        assert_field(result, "tool_versions"),
        assert_field(result, "summary"),
    ]
    score = sum(1 for a in assertions if a["ok"]) / len(assertions)
    return {"status": "pass" if score == 1.0 else "fail", "score": score, "assertions": assertions}


async def _eval_coverage_thresholds(ws: str) -> dict:
    from unittest.mock import patch, MagicMock
    from esd_mcp_coverage.server import report
    with patch("subprocess.run") as mock_run, patch("shutil.which", return_value="/usr/bin/gcovr"):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        raw = await report(workspace=ws)
    result = json.loads(raw)
    assertions = [
        assert_field(result, "line_threshold"),
        assert_field(result, "branch_threshold"),
        {"assertion": "line_threshold == 90.0", "ok": result.get("line_threshold") == 90.0},
        {"assertion": "branch_threshold == 80.0", "ok": result.get("branch_threshold") == 80.0},
    ]
    score = sum(1 for a in assertions if a["ok"]) / len(assertions)
    return {"status": "pass" if score == 1.0 else "fail", "score": score, "assertions": assertions}


# ── Case registry ─────────────────────────────────────────────────────────────

ALL_CASES: list[EvalCase] = [
    EvalCase("EVAL_REQS_001", "requirements", "parse_needs on empty workspace returns empty graph", _eval_reqs_parse_empty),
    EvalCase("EVAL_REQS_002", "requirements", "create_need(SWRQ) creates item and parse finds it", _eval_reqs_create_swrq),
    EvalCase("EVAL_TRACE_001", "traceability", "gap_report with no needs.json returns R0 violation", _eval_trace_gap_report_no_needs),
    EvalCase("EVAL_BUILD_001", "build", "configure() returns GateResult schema with all required fields", _eval_build_schema),
    EvalCase("EVAL_COV_001", "coverage", "report() thresholds are 90% line / 80% branch", _eval_coverage_thresholds),
]

SUITES: dict[str, list[EvalCase]] = {}
for case in ALL_CASES:
    SUITES.setdefault(case.suite, []).append(case)
SUITES["all"] = ALL_CASES


# ── Runner ────────────────────────────────────────────────────────────────────

async def run_case(case: EvalCase) -> EvalResult:
    t0 = time.monotonic()
    with tempfile.TemporaryDirectory() as ws:
        try:
            outcome = await case.fn(ws)
            duration = int((time.monotonic() - t0) * 1000)
            return EvalResult(
                case_id=case.id,
                status=outcome.get("status", "fail"),
                score=outcome.get("score", 0.0),
                details=case.description,
                duration_ms=duration,
                assertions=outcome.get("assertions", []),
            )
        except Exception as exc:
            duration = int((time.monotonic() - t0) * 1000)
            return EvalResult(
                case_id=case.id, status="error", score=0.0,
                details=traceback.format_exc(),
                duration_ms=duration,
            )


async def run_suite(suite_name: str = "all") -> list[EvalResult]:
    cases = SUITES.get(suite_name, [])
    if not cases:
        print(f"No cases in suite '{suite_name}'. Available: {list(SUITES.keys())}")
        return []
    results = []
    for case in cases:
        print(f"  [{case.id}] {case.description[:60]}…", flush=True)
        result = await run_case(case)
        symbol = "✓" if result.status == "pass" else "✗"
        print(f"  {symbol} {result.status} (score={result.score:.2f}, {result.duration_ms}ms)", flush=True)
        results.append(result)
    return results


def print_report(results: list[EvalResult]) -> None:
    passed = sum(1 for r in results if r.status == "pass")
    total = len(results)
    avg_score = sum(r.score for r in results) / total if total else 0.0
    print(f"\n{'=' * 60}")
    print(f"  ESD AI Eval Report: {passed}/{total} passed, avg score={avg_score:.2f}")
    print(f"{'=' * 60}")
    for r in results:
        icon = "✅" if r.status == "pass" else ("❌" if r.status == "fail" else "💥")
        print(f"  {icon} {r.case_id} — {r.status} ({r.score:.0%}) {r.duration_ms}ms")
        for a in r.assertions:
            ok = "  ✓" if a.get("ok") else "  ✗"
            print(f"       {ok} {a['assertion']}")


def save_report(results: list[EvalResult], output_dir: str = "evidence") -> str:
    Path(output_dir).mkdir(parents=True, exist_ok=True)
    path = Path(output_dir) / f"eval-{uuid.uuid4().hex[:8]}.json"
    path.write_text(json.dumps([asdict(r) for r in results], indent=2))
    return str(path)


# ── CLI ───────────────────────────────────────────────────────────────────────

def _cli() -> None:
    import argparse
    parser = argparse.ArgumentParser(description="ESD AI Eval Runner")
    sub = parser.add_subparsers(dest="cmd")

    run_p = sub.add_parser("run")
    run_p.add_argument("--suite", default="all")
    run_p.add_argument("--save", action="store_true")

    sub.add_parser("suites")
    args = parser.parse_args()

    if args.cmd == "suites":
        for name, cases in SUITES.items():
            if name == "all":
                continue
            print(f"  {name}: {len(cases)} case(s)")
        return

    if args.cmd == "run":
        print(f"\nRunning eval suite: {args.suite}\n")
        results = asyncio.run(run_suite(args.suite))
        print_report(results)
        if args.save:
            path = save_report(results)
            print(f"\n  Report saved: {path}")
        failed = sum(1 for r in results if r.status != "pass")
        sys.exit(failed)
    else:
        parser.print_help()


if __name__ == "__main__":
    _cli()
