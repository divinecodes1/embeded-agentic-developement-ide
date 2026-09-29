"""Machine-readable evaluation reports and model comparison.

A report is evidence, so it records what produced it (tool or model, commit,
timestamp) alongside the scores. Comparison never fills in a score that was
not measured: an absent suite stays absent, because a fabricated zero would
be indistinguishable from a genuine failure.
"""
from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from pathlib import Path
from typing import Any


def _commit_sha() -> str:
    try:
        proc = subprocess.run(["git", "rev-parse", "HEAD"],
                              cwd=Path(__file__).resolve().parents[1],
                              capture_output=True, text=True, timeout=5)
        return proc.stdout.strip() if proc.returncode == 0 else "unversioned"
    except (OSError, subprocess.SubprocessError):
        return "unavailable"


def build_report(results: list[dict[str, Any]], model: str = "deterministic-tools") -> dict:
    """Aggregate case results into a report with provenance."""
    suites: dict[str, dict[str, Any]] = {}
    for result in results:
        suite = suites.setdefault(result.get("suite", "unknown"),
                                  {"cases": 0, "passed": 0, "score": 0.0, "case_ids": []})
        suite["cases"] += 1
        suite["passed"] += int(result["status"] == "pass")
        suite["score"] += float(result["score"])
        suite["case_ids"].append(result["case_id"])
    for suite in suites.values():
        suite["score"] = round(suite["score"] / suite["cases"], 4) if suite["cases"] else 0.0

    total = len(results)
    overall = round(sum(float(r["score"]) for r in results) / total, 4) if total else 0.0
    return {
        "schema": "esd-ai/eval-report@1",
        "timestamp": datetime.now(UTC).isoformat(),
        "commitSha": _commit_sha(),
        "model": model,
        "cases": total,
        "passed": sum(1 for r in results if r["status"] == "pass"),
        "score": overall,
        "suites": suites,
        "results": results,
    }


def compare_models(records: list[dict[str, Any]]) -> dict[str, dict[str, float | None]]:
    """Compare per-suite scores across model records.

    A suite a model was never evaluated on maps to None, and is left out of
    that model's mean rather than counted as zero.
    """
    every_suite = sorted({suite for record in records for suite in record.get("suites", {})})
    table: dict[str, dict[str, float | None]] = {}
    for record in records:
        measured = record.get("suites", {})
        row: dict[str, float | None] = {
            suite: (float(measured[suite]) if suite in measured else None)
            for suite in every_suite
        }
        values = [v for v in row.values() if v is not None]
        row["mean"] = round(sum(values) / len(values), 4) if values else None
        row["unmeasured"] = [s for s in every_suite if row[s] is None]
        table[record["model"]] = row
    return table


def check_baseline(report: dict, baseline: dict, tolerance: float = 0.02) -> list[str]:
    """Return a regression message per suite that dropped by more than tolerance.

    A suite present in the baseline but missing from the report is itself a
    regression: coverage of that category disappeared.
    """
    failures: list[str] = []
    for suite, recorded in baseline.get("suites", {}).items():
        previous = float(recorded["score"])
        if suite not in report.get("suites", {}):
            failures.append(f"{suite}: no longer evaluated (baseline score {previous:.4f})")
            continue
        current = float(report["suites"][suite]["score"])
        if current < previous - tolerance:
            failures.append(
                f"{suite}: {current:.4f} < {previous:.4f} - {tolerance:.2f} tolerance")
    previous_overall = float(baseline.get("score", 0.0))
    if float(report.get("score", 0.0)) < previous_overall - tolerance:
        failures.append(
            f"overall: {report['score']:.4f} < {previous_overall:.4f} - {tolerance:.2f} tolerance")
    return failures


def render_markdown(report: dict) -> str:
    """Render a human-readable evaluation report."""
    lines = [
        "# EmbedBench-lite Evaluation Report",
        "",
        f"- **Generated:** {report['timestamp']}",
        f"- **Commit:** `{report['commitSha']}`",
        f"- **Under evaluation:** {report['model']}",
        f"- **Overall score:** {report['score']:.4f} ({report['passed']}/{report['cases']} cases passed)",
        "",
        "## Scores by suite",
        "",
        "| Suite | Cases | Passed | Score |",
        "|---|---:|---:|---:|",
    ]
    for name in sorted(report["suites"]):
        suite = report["suites"][name]
        lines.append(f"| {name} | {suite['cases']} | {suite['passed']} | {suite['score']:.4f} |")
    lines += ["", "## Cases", "", "| Case | Suite | Status | Score | Assertions |", "|---|---|---|---:|---:|"]
    for result in report["results"]:
        passed = sum(1 for a in result.get("assertions", []) if a.get("ok"))
        total = len(result.get("assertions", []))
        lines.append(f"| `{result['case_id']}` | {result.get('suite', '-')} | "
                     f"{result['status']} | {result['score']:.2f} | {passed}/{total} |")
    failed = [r for r in report["results"] if r["status"] != "pass"]
    if failed:
        lines += ["", "## Failed assertions", ""]
        for result in failed:
            lines.append(f"### `{result['case_id']}`")
            for assertion in result.get("assertions", []):
                if not assertion.get("ok"):
                    lines.append(f"- {assertion['assertion']} — got `{assertion.get('got')}`")
            lines.append("")
    return "\n".join(lines) + "\n"
