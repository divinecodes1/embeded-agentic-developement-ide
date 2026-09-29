"""EmbedBench-lite — agent and platform quality evaluation runner.

Each task in eval/tasks/ names an oracle in eval/oracles.py. An oracle drives
the real MCP tool implementations against a scratch workspace and asserts an
observable outcome, so a task scores only when the platform genuinely behaves
as specified. Task metadata is never its own evidence.

Usage:
    python -m eval.runner run --suite all
    python -m eval.runner run --suite SWE.1 --save
    python -m eval.runner run --suite all --check-baseline
    python -m eval.runner baseline --write
    python -m eval.runner suites
"""
from __future__ import annotations

import argparse
import json
import sys
import tempfile
import time
import traceback
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from eval.oracles import ORACLES
from eval.report import build_report, check_baseline, render_markdown

REPO = Path(__file__).resolve().parents[1]
TASKS_DIR = Path(__file__).resolve().parent / "tasks"
BASELINE_PATH = Path(__file__).resolve().parent / "baseline.json"


@dataclass
class EvalCase:
    id: str
    suite: str
    description: str
    oracle: str
    spec: dict[str, Any]


@dataclass
class EvalResult:
    case_id: str
    suite: str
    status: str            # "pass" | "fail" | "error"
    score: float           # 0.0 to 1.0
    details: str
    duration_ms: int
    assertions: list[dict] = field(default_factory=list)


def load_cases() -> list[EvalCase]:
    """Load the task corpus. A malformed or unbound task is a hard error."""
    cases: list[EvalCase] = []
    for path in sorted(TASKS_DIR.glob("*.json")):
        task = json.loads(path.read_text(encoding="utf-8"))
        check = task.get("check")
        if not isinstance(check, dict) or check.get("oracle") not in ORACLES:
            raise ValueError(f"{path.name}: task is not bound to a known oracle")
        if len(str(task.get("prompt", ""))) < 30:
            raise ValueError(f"{path.name}: task prompt is not a meaningful specification")
        cases.append(EvalCase(
            id=str(task["id"]), suite=str(task.get("suite", "unknown")),
            description=str(task["prompt"]), oracle=check["oracle"],
            spec=dict(check.get("spec", {}))))
    return cases


def run_case(case: EvalCase) -> EvalResult:
    started = time.monotonic()
    with tempfile.TemporaryDirectory() as workspace:
        try:
            assertions = ORACLES[case.oracle](workspace, case.spec)
            if not assertions:
                raise ValueError("oracle produced no assertions")
            score = sum(1 for a in assertions if a["ok"]) / len(assertions)
            return EvalResult(
                case_id=case.id, suite=case.suite,
                status="pass" if score == 1.0 else "fail",
                score=round(score, 4), details=case.description,
                duration_ms=int((time.monotonic() - started) * 1000),
                assertions=assertions)
        except Exception:
            return EvalResult(
                case_id=case.id, suite=case.suite, status="error", score=0.0,
                details=traceback.format_exc()[-2000:],
                duration_ms=int((time.monotonic() - started) * 1000))


def run_suite(suite: str = "all") -> list[EvalResult]:
    cases = load_cases()
    if suite != "all":
        cases = [c for c in cases if c.suite == suite]
    if not cases:
        raise SystemExit(f"No cases in suite '{suite}'")
    results = []
    for case in cases:
        result = run_case(case)
        mark = "PASS" if result.status == "pass" else result.status.upper()
        print(f"  [{mark:5}] {case.id}  {case.suite:9} {case.description[:58]}"
              f"  ({result.score:.2f}, {result.duration_ms}ms)", flush=True)
        if result.status == "error":
            print(f"          {result.details.strip().splitlines()[-1][:140]}", flush=True)
        for assertion in result.assertions:
            if not assertion["ok"]:
                print(f"          FAILED: {assertion['assertion']} "
                      f"(got {assertion.get('got')!r})", flush=True)
        results.append(result)
    return results


def _cli() -> None:
    parser = argparse.ArgumentParser(description="ESD AI EmbedBench-lite runner")
    sub = parser.add_subparsers(dest="cmd", required=True)

    run_parser = sub.add_parser("run")
    run_parser.add_argument("--suite", default="all")
    run_parser.add_argument("--save", action="store_true",
                            help="write JSON evidence and the Markdown report")
    run_parser.add_argument("--check-baseline", action="store_true",
                            help="fail if any suite regressed beyond the tolerance")
    run_parser.add_argument("--tolerance", type=float, default=0.02)
    run_parser.add_argument("--model", default="deterministic-tools")

    baseline_parser = sub.add_parser("baseline")
    baseline_parser.add_argument("--write", action="store_true")

    sub.add_parser("suites")
    args = parser.parse_args()

    if args.cmd == "suites":
        suites: dict[str, int] = {}
        for case in load_cases():
            suites[case.suite] = suites.get(case.suite, 0) + 1
        for name, count in sorted(suites.items()):
            print(f"  {name}: {count} case(s)")
        return

    if args.cmd == "baseline":
        results = run_suite("all")
        report = build_report([asdict(r) for r in results])
        if args.write:
            BASELINE_PATH.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
            print(f"\nBaseline written: {BASELINE_PATH}")
        else:
            print(json.dumps(report["suites"], indent=2))
        return

    print(f"\nRunning eval suite: {args.suite}\n")
    results = run_suite(args.suite)
    report = build_report([asdict(r) for r in results], model=args.model)

    print(f"\n{'=' * 72}")
    print(f"  Score {report['score']:.4f} — {report['passed']}/{report['cases']} cases passed")
    for name in sorted(report["suites"]):
        suite = report["suites"][name]
        print(f"    {name:10} {suite['score']:.4f}  ({suite['passed']}/{suite['cases']})")
    print(f"{'=' * 72}")

    if args.save:
        evidence = REPO / "evidence"
        evidence.mkdir(parents=True, exist_ok=True)
        json_path = evidence / f"eval-{report['commitSha'][:8]}.json"
        json_path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        docs = REPO / "docs" / "eval"
        docs.mkdir(parents=True, exist_ok=True)
        (docs / "embedbench-lite-report.md").write_text(render_markdown(report), encoding="utf-8")
        print(f"  Evidence: {json_path}")
        print(f"  Report:   {docs / 'embedbench-lite-report.md'}")

    exit_code = 0
    if args.check_baseline:
        if not BASELINE_PATH.exists():
            print("\nNo baseline recorded. Run: python -m eval.runner baseline --write")
            exit_code = 1
        else:
            regressions = check_baseline(report, json.loads(BASELINE_PATH.read_text()),
                                         args.tolerance)
            if regressions:
                print("\nScore regression blocks this change:")
                for message in regressions:
                    print(f"  - {message}")
                exit_code = 1
            else:
                print("\nNo score regression against the recorded baseline.")

    failed = sum(1 for r in results if r.status != "pass")
    sys.exit(exit_code or (1 if failed else 0))


if __name__ == "__main__":
    _cli()
