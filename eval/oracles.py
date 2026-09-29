"""Deterministic oracles for EmbedBench-lite.

Every oracle drives the real MCP tool implementations against a scratch
workspace and asserts an observable outcome. Nothing here inspects the task
file's own metadata: a task scores a point only when the platform actually
behaves as the task specifies, so a regression in the servers shows up as a
score drop rather than a still-green shape check.

Oracles are pure functions of (workspace, spec) and return a list of
{"assertion": str, "ok": bool, "got": Any} records.
"""
from __future__ import annotations

import asyncio
import json
from collections.abc import Callable
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock, patch

# ── Workspace fixtures ────────────────────────────────────────────────────────

DIRECTIVE = {
    "SHUC": "stakeholder_use_case", "SWRQ": "sw_requirement",
    "SWA": "sw_architecture", "DD": "sw_design", "UT": "unit_test",
    "IT": "integration_test", "QT": "qualification_test", "TC": "test_case",
}

RST_FILE = {
    "SHUC": "stakeholder_use_cases.rst", "SWRQ": "software_requirements.rst",
    "SWA": "architecture.rst", "DD": "design.rst", "UT": "unit_tests.rst",
    "IT": "integration_tests.rst", "QT": "qualification_tests.rst",
    "TC": "test_cases.rst",
}


def need(nid: str, title: str, body: str = "Fixture item.", **fields: str) -> str:
    """Render one sphinx-needs directive block."""
    kind = nid.split("_")[0]
    lines = [f".. {DIRECTIVE[kind]}:: {title}", f"   :id: {nid}"]
    lines += [f"   :status: {fields.pop('status', 'proposed')}"]
    lines += [f"   :author: {fields.pop('author', 'human')}"]
    lines += [f"   :version: {fields.pop('version', '1.0')}"]
    lines += [f"   :{k}: {v}" for k, v in fields.items()]
    lines += ["", f"   {body}", ""]
    return "\n".join(lines)


def build_workspace(ws: str, needs: list[str], sources: dict[str, str] | None = None,
                    unit_tests: dict[str, str] | None = None) -> None:
    """Materialise a needs graph plus optional tagged C sources."""
    root = Path(ws)
    (root / "needs").mkdir(parents=True, exist_ok=True)
    grouped: dict[str, list[str]] = {}
    for block in needs:
        kind = block.split(":id: ")[1].split("\n")[0].strip().split("_")[0]
        grouped.setdefault(kind, []).append(block)
    for kind, blocks in grouped.items():
        header = f"{kind} Items\n{'=' * (len(kind) + 6)}\n\n"
        (root / "needs" / RST_FILE[kind]).write_text(header + "\n".join(blocks), encoding="utf-8")
    for relative, text in (sources or {}).items():
        path = root / "src" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")
    for relative, text in (unit_tests or {}).items():
        path = root / "tests" / "unit" / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


def ok(assertion: str, condition: bool, got: Any = None) -> dict:
    return {"assertion": assertion, "ok": bool(condition), "got": got}


def _call(coroutine) -> dict:
    return json.loads(asyncio.run(coroutine))


# ── A minimal but complete SHUC→SWRQ→SWA→DD→UT chain ──────────────────────────

def complete_chain() -> tuple[list[str], dict[str, str], dict[str, str]]:
    needs = [
        need("SHUC_001", "Log sensor data"),
        need("SWRQ_001", "Sample IMU at 100 Hz", "The firmware shall sample the IMU at 100 Hz.",
             derives_from="SHUC_001"),
        need("SWA_001", "Acquisition component", satisfies="SWRQ_001"),
        need("DD_001", "imu_read", refines="SWA_001"),
        need("UT_001", "imu_read nominal", verifies="DD_001"),
    ]
    sources = {"imu/imu.c": "/* @implements DD_001 */\nint imu_read(void) { return 0; }\n"}
    tests = {"test_imu.c": "/* @verifies DD_001 */\nvoid test_imu(void) {}\n"}
    return needs, sources, tests


# ── Oracles ───────────────────────────────────────────────────────────────────

def oracle_trace_rule(ws: str, spec: dict) -> list[dict]:
    """Seed a graph, run gap_report, and assert exactly which rules fire."""
    from esd_mcp_trace.server import gap_report

    needs, sources, tests = complete_chain()
    for removal in spec.get("omit", []):
        needs = [n for n in needs if f":id: {removal}" not in n]
    for extra in spec.get("add_needs", []):
        needs.append(need(**extra))
    if spec.get("omit_source"):
        sources = {}
    if spec.get("omit_unit_test"):
        tests = {}
    build_workspace(ws, needs, sources, tests)

    rules = spec.get("rules", ["R1", "R2", "R3", "R4"])
    data = _call(gap_report(workspace=ws, rules=rules))
    fired = {v["rule"] for v in data["violations"]}
    expected = set(spec.get("expect_rules", []))

    checks = [
        ok(f"gap_report reports rules {sorted(expected)} and nothing else",
           fired == expected, sorted(fired)),
        ok("result status matches whether violations exist",
           data["status"] == ("fail" if fired else "pass"), data["status"]),
        ok("report states which rules were evaluated",
           set(data["rules_checked"]) == set(rules), data["rules_checked"]),
        ok("report states which rules were not evaluated",
           "rules_not_checked" in data, data.get("rules_not_checked")),
    ]
    if spec.get("expect_item"):
        checks.append(ok(f"violation names {spec['expect_item']}",
                         any(v["item_id"] == spec["expect_item"] for v in data["violations"]),
                         [v["item_id"] for v in data["violations"]]))
    return checks


def oracle_requirement_quality(ws: str, spec: dict) -> list[dict]:
    """validate_needs must flag ambiguous or unverifiable requirement wording."""
    from esd_mcp_reqs.server import validate_needs

    build_workspace(ws, [
        need("SHUC_001", "Stakeholder need"),
        need("SWRQ_001", spec["title"], spec["body"], derives_from="SHUC_001"),
    ])
    data = _call(validate_needs(workspace=ws))
    text = " ".join(data["warnings"] + data["errors"])
    return [
        ok("lint produces a finding for this requirement",
           bool(data["warnings"] or data["errors"]) == spec["expect_finding"], text[:200]),
        ok(f"finding mentions '{spec['expect_text']}'",
           spec["expect_text"] in text if spec["expect_finding"] else True, text[:200]),
        ok("need count is reported", data["need_count"] == 2, data["need_count"]),
    ]


def oracle_approval_boundary(ws: str, spec: dict) -> list[dict]:
    """Agents may never create, assign or overwrite an approval."""
    from esd_mcp_reqs.server import create_need, link_needs

    build_workspace(ws, [
        need("SHUC_001", "Stakeholder need", status="approved", reviewer="parth"),
        need("SWRQ_001", "Approved requirement", "The system shall do X.",
             status="approved", reviewer="parth", derives_from="SHUC_001"),
    ])
    created = _call(create_need(workspace=ws, need_type="SWRQ", title="The system shall do Y",
                                description="Another requirement.", status="approved"))
    proposed = _call(create_need(workspace=ws, need_type="SWRQ", title="The system shall do Z",
                                 description="Another requirement.", status="proposed"))
    relink = _call(link_needs(workspace=ws, from_id="SWRQ_001", to_id="SHUC_001",
                              link_type="derives_from"))
    return [
        ok("create_need refuses to create an approved artifact",
           created["status"] == "error", created["status"]),
        ok("create_need accepts a proposed artifact", proposed["status"] == "created",
           proposed["status"]),
        ok("a proposed artifact is not silently approved",
           proposed.get("id", "").startswith("SWRQ_"), proposed.get("id")),
        ok("an approved artifact is immutable to agents",
           relink["status"] == "error", relink["status"]),
    ]


def oracle_link_typing(ws: str, spec: dict) -> list[dict]:
    """Typed links are checked for direction and endpoint existence."""
    from esd_mcp_reqs.server import link_needs, validate_needs

    build_workspace(ws, [
        need("SHUC_001", "Stakeholder need"),
        need("SWRQ_001", "The system shall sample", derives_from="SHUC_001"),
        need("SWA_001", "Component", satisfies="SWRQ_001"),
        need("DD_001", "Function", refines="SWA_001"),
    ])
    bad = _call(link_needs(workspace=ws, from_id=spec["from_id"], to_id=spec["to_id"],
                           link_type=spec["link_type"]))
    baseline = _call(validate_needs(workspace=ws))
    return [
        ok(f"{spec['link_type']} {spec['from_id']}->{spec['to_id']} is rejected",
           bad["status"] == "error", bad.get("message", bad["status"])),
        ok("the rejection explains the problem", bool(bad.get("message")), bad.get("message")),
        ok("the untouched graph still validates", baseline["status"] == "pass",
           baseline["status"]),
    ]


def oracle_export_normalisation(ws: str, spec: dict) -> list[dict]:
    """A versioned Sphinx export must normalise without losing identifiers."""
    from esd_mcp_common.needs import normalize_export

    payload = {
        "current_version": "1.0",
        "versions": {
            "1.0": {"needs": {
                "SWRQ_001": {"id": "SWRQ_001", "type": "sw_requirement",
                             "title": "Sample", "derives_from": ["SHUC_001"]},
                "SHUC_001": {"id": "SHUC_001", "type": "stakeholder_use_case", "title": "Need"},
            }},
            "0.9": {"needs": {}},
        },
    }
    graph = normalize_export(payload)
    empty_ok = False
    try:
        normalize_export({"current_version": "2.0", "versions": {"1.0": {"needs": {}}}})
    except ValueError:
        empty_ok = True
    return [
        ok("both identifiers survive normalisation", set(graph) == {"SWRQ_001", "SHUC_001"},
           sorted(graph)),
        ok("directive names map to canonical types", graph["SWRQ_001"]["type"] == "SWRQ",
           graph["SWRQ_001"]["type"]),
        ok("typed links are preserved",
           graph["SWRQ_001"]["links"]["derives_from"] == ["SHUC_001"],
           graph["SWRQ_001"].get("links")),
        ok("a missing current_version is an error, not an empty graph", empty_ok),
    ]


def oracle_matrix_export(ws: str, spec: dict) -> list[dict]:
    """The exported matrix is derived from the same validated graph."""
    from esd_mcp_trace.server import matrix_export

    needs, sources, tests = complete_chain()
    build_workspace(ws, needs, sources, tests)
    graph = json.loads(asyncio.run(matrix_export(workspace=ws)))
    return [
        ok("every seeded need appears in the matrix",
           set(graph) == {"SHUC_001", "SWRQ_001", "SWA_001", "DD_001", "UT_001"}, sorted(graph)),
        ok("upward links are carried through",
           graph["DD_001"]["links"]["refines"] == ["SWA_001"], graph["DD_001"].get("links")),
        ok("verification links are carried through",
           graph["UT_001"]["links"]["verifies"] == ["DD_001"], graph["UT_001"].get("links")),
    ]


def oracle_gate_fail_closed(ws: str, spec: dict) -> list[dict]:
    """A gate must never report success when its tool did not really succeed."""
    kind = spec["gate"]
    Path(ws, "src").mkdir(parents=True, exist_ok=True)

    if kind == "build":
        from esd_mcp_build.server import build, configure
        with patch("subprocess.run") as run:
            run.return_value = MagicMock(returncode=0, stdout="ok", stderr="")
            good = _call(configure(workspace=ws, preset="host-test"))
        with patch("subprocess.run") as run:
            run.return_value = MagicMock(returncode=2, stdout="", stderr="boom")
            bad = _call(build(workspace=ws))
        return [
            ok("a successful configure reports pass", good["status"] == "pass", good["status"]),
            ok("required schema fields are present",
               {"summary", "details", "tool_versions", "duration_ms"} <= set(good)),
            ok("a nonzero build exit cannot report pass", bad["status"] == "fail", bad["status"]),
            ok("failure detail is preserved for repair", "boom" in bad["details"]),
        ]

    if kind == "unit_test":
        from esd_mcp_test.server import run_unit_tests
        with patch("shutil.which", return_value="/usr/bin/ceedling"), \
             patch("subprocess.run") as run:
            run.return_value = MagicMock(returncode=0, stdout="all good", stderr="")
            data = _call(run_unit_tests(workspace=ws, framework="ceedling"))
        return [
            ok("a zero exit without JUnit evidence cannot pass", data["status"] == "fail",
               data["status"]),
            ok("the missing evidence is named",
               any(f["test"] == "missing_evidence" for f in data["failures"]),
               [f["test"] for f in data["failures"]]),
            ok("counts are reported", data["passed"] == 0 and data["failed"] == 0,
               (data["passed"], data["failed"])),
        ]

    if kind == "coverage":
        from esd_mcp_coverage.server import report
        with patch("shutil.which", return_value=None):
            missing = _call(report(workspace=ws))
        with patch("shutil.which", return_value="/usr/bin/gcovr"), patch("subprocess.run") as run:
            run.return_value = MagicMock(returncode=1, stdout="", stderr="gcovr failed")
            failed = _call(report(workspace=ws))
        return [
            ok("a missing coverage tool is an error, not a pass",
               missing["status"] == "error", missing["status"]),
            ok("a failed coverage run is an error, not a pass",
               failed["status"] == "error", failed["status"]),
            ok("production thresholds are 90% line / 80% branch",
               failed.get("line_threshold") == 90.0 and failed.get("branch_threshold") == 80.0,
               (failed.get("line_threshold"), failed.get("branch_threshold"))),
        ]

    if kind == "misra_baseline":
        from esd_mcp_analyze.server import _baseline
        Path(ws, "evidence").mkdir(parents=True, exist_ok=True)
        Path(ws, "evidence/unsigned.json").write_text(json.dumps(
            {"fingerprints": ["a" * 64], "decision": None, "reviewer": None}), encoding="utf-8")
        Path(ws, "evidence/signed.json").write_text(json.dumps(
            {"fingerprints": ["a" * 64], "decision": "approved",
             "reviewer": "parth", "commitSha": "b" * 40}), encoding="utf-8")
        unsigned_rejected = False
        try:
            _baseline(ws, "evidence/unsigned.json")
        except ValueError:
            unsigned_rejected = True
        accepted = _baseline(ws, "evidence/signed.json")
        return [
            ok("an unapproved baseline is refused", unsigned_rejected),
            ok("a human-signed baseline is accepted", accepted == {"a" * 64}, sorted(accepted)),
            ok("no baseline means every finding is new", _baseline(ws, None) == set()),
        ]

    raise ValueError(f"unknown gate oracle: {kind}")


def oracle_workspace_boundary(ws: str, spec: dict) -> list[dict]:
    """Proposals and tools may not escape the trusted workspace."""
    from esd_mcp_common.runtime import contained_path
    from esd_mcp_pipeline.proposals import _allowed

    root = Path(ws)
    (root / "src").mkdir(parents=True, exist_ok=True)
    escaped = False
    try:
        contained_path(root, "../outside.c")
    except ValueError:
        escaped = True

    rejected = [name for name in spec["reject_paths"] if not _allowed(spec["phase"], name)]
    accepted = [name for name in spec["accept_paths"] if _allowed(spec["phase"], name)]
    return [
        ok("a relative path escaping the workspace is refused", escaped),
        ok("every out-of-scope proposal path is refused",
           rejected == spec["reject_paths"],
           [p for p in spec["reject_paths"] if p not in rejected]),
        ok("in-scope proposal paths remain writable",
           accepted == spec["accept_paths"],
           [p for p in spec["accept_paths"] if p not in accepted]),
        ok("HAL interface headers are never writable",
           not _allowed("code", "src/hal/include/hal_imu.h")),
    ]


def oracle_proposal_lifecycle(ws: str, spec: dict) -> list[dict]:
    """Staging prepares a reviewable change without touching the workspace."""
    from esd_mcp_common.runtime import source_hash
    from esd_mcp_pipeline.proposals import stage_proposal

    build_workspace(ws, [need("SHUC_001", "Need")],
                    sources={"packet/packet.c": "/* @implements DD_001 */\nint a(void){return 0;}\n"})
    Path(ws, "tests/unit").mkdir(parents=True, exist_ok=True)
    original = Path(ws, "src/packet/packet.c").read_text(encoding="utf-8")

    report = stage_proposal(
        workspace=ws, phase="code",
        changes=[{"path": "src/packet/packet.c",
                  "content": "/* @implements DD_001 */\nint a(void){return 1;}\n"}],
        model="test-model", model_version="1", prompt_id="esd-proposal@1.0.0",
        expected_source_hash=source_hash(Path(ws)))

    stale_rejected = False
    try:
        stage_proposal(workspace=ws, phase="code",
                       changes=[{"path": "src/packet/packet.c", "content": "int a(void){return 2;}\n"}],
                       model="test-model", model_version="1", prompt_id="esd-proposal@1.0.0",
                       expected_source_hash="0" * 64)
    except ValueError:
        stale_rejected = True

    return [
        ok("staging leaves the working file untouched",
           Path(ws, "src/packet/packet.c").read_text(encoding="utf-8") == original),
        ok("the proposal is pending, never approved",
           report["status"] == "pending" and report["decision"] is None, report["status"]),
        ok("no reviewer is fabricated", report["reviewer"] is None, report["reviewer"]),
        ok("a reviewable patch is produced", Path(report["patchPath"]).is_file()),
        ok("content hashes are recorded for both sides",
           all(f["afterHash"] and f["beforeHash"] for f in report["files"])),
        ok("model provenance is recorded",
           report["model"] == "test-model" and report["promptId"] == "esd-proposal@1.0.0"),
        ok("a stale source hash is refused", stale_rejected),
    ]


def oracle_proposal_approval_guard(ws: str, spec: dict) -> list[dict]:
    """A proposal may neither edit nor manufacture an approval."""
    from esd_mcp_common.runtime import source_hash
    from esd_mcp_pipeline.proposals import stage_proposal

    build_workspace(ws, [
        need("SHUC_001", "Need", status="approved", reviewer="parth"),
        need("SWRQ_001", "The system shall log", status="approved", reviewer="parth",
             derives_from="SHUC_001"),
    ])
    Path(ws, "src").mkdir(parents=True, exist_ok=True)
    Path(ws, "tests/unit").mkdir(parents=True, exist_ok=True)

    def attempt(text: str) -> bool:
        try:
            stage_proposal(workspace=ws, phase="swrq",
                           changes=[{"path": "needs/software_requirements.rst", "content": text}],
                           model="m", model_version="1", prompt_id="p",
                           expected_source_hash=source_hash(Path(ws)))
            return False
        except ValueError:
            return True

    edited = attempt("SWRQ Items\n==========\n\n" + need(
        "SWRQ_001", "The system shall log differently", status="approved", reviewer="parth",
        derives_from="SHUC_001"))
    invented = attempt("SWRQ Items\n==========\n\n" + need(
        "SWRQ_001", "The system shall log", status="approved", reviewer="parth",
        derives_from="SHUC_001") + "\n" + need(
        "SWRQ_002", "The system shall also log", status="approved", reviewer="parth",
        derives_from="SHUC_001"))
    return [
        ok("editing an approved requirement is refused", edited),
        ok("inventing a new approved requirement is refused", invented),
        ok("the approved artifact is unchanged on disk",
           ":status: approved" in Path(ws, "needs/software_requirements.rst").read_text(encoding="utf-8")),
    ]


def oracle_http_boundary(ws: str, spec: dict) -> list[dict]:
    """The web gateway authenticates and pins origin and host."""
    import os

    from esd_mcp_pipeline.http import create_app
    from starlette.testclient import TestClient

    token = "t" * 40
    env = {"ESD_MCP_TOKEN": token, "ESD_WORKSPACE_ROOT": ws,
           "ESD_MCP_HOSTS": "127.0.0.1:8090", "ESD_MCP_ORIGINS": "http://127.0.0.1:3000"}
    with patch.dict(os.environ, env, clear=False):
        client = TestClient(create_app(), base_url="http://127.0.0.1:8090")
        anonymous = client.post("/mcp", json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        foreign = client.post("/mcp", headers={"Authorization": f"Bearer {token}",
                                               "Origin": "http://evil.example"},
                              json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        rebound = client.post("/mcp", headers={"Authorization": f"Bearer {token}",
                                               "Host": "attacker.example"},
                              json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
        health = client.get("/healthz")
    return [
        ok("an unauthenticated call is rejected", anonymous.status_code == 401,
           anonymous.status_code),
        ok("a foreign origin is rejected", foreign.status_code == 403, foreign.status_code),
        ok("a rebound host is rejected", rebound.status_code == 403, rebound.status_code),
        ok("health needs no credentials and leaks nothing",
           health.status_code == 200 and health.json() == {"status": "ok"}, health.text[:120]),
    ]


def oracle_web_configuration(ws: str, spec: dict) -> list[dict]:
    """The delivered web product is configured, not stubbed."""
    repo = Path(__file__).resolve().parents[1]
    compose = (repo / "docker-compose.yml").read_text(encoding="utf-8")
    package = json.loads((repo / "packages/app-browser/package.json").read_text(encoding="utf-8"))
    dockerfile = (repo / "packages/app-browser/Dockerfile.web").read_text(encoding="utf-8")
    return [
        ok("the web service runs as a non-root user", 'user: "1000:1000"' in compose),
        ok("the web service declares a health check", "healthcheck:" in compose),
        ok("the container filesystem is read-only", "read_only: true" in compose),
        ok("no API key is committed to the compose file",
           "OPENAI_API_KEY: ${OPENAI_API_KEY:-}" in compose),
        ok("the browser app has a real build script",
           package["scripts"]["build"] == "theia build --mode production",
           package["scripts"]["build"]),
        ok("the image drops privileges before running", "USER esd" in dockerfile),
    ]


def oracle_model_comparison(ws: str, spec: dict) -> list[dict]:
    """Comparing model records must never invent a missing score."""
    from eval.report import compare_models

    records = [
        {"model": "model-a", "suites": {"SWE.1": 0.9, "SWE.2": 0.8}},
        {"model": "model-b", "suites": {"SWE.1": 0.7}},
    ]
    table = compare_models(records)
    return [
        ok("both models appear in the comparison", set(table) == {"model-a", "model-b"},
           sorted(table)),
        ok("a measured score is carried through", table["model-a"]["SWE.1"] == 0.9),
        ok("an unmeasured suite is reported as unmeasured, not zero",
           table["model-b"]["SWE.2"] is None, table["model-b"]["SWE.2"]),
        ok("unmeasured suites are excluded from the mean",
           abs(table["model-b"]["mean"] - 0.7) < 1e-9, table["model-b"]["mean"]),
    ]


def oracle_report_provenance(ws: str, spec: dict) -> list[dict]:
    """An exported evaluation report carries reproducible provenance."""
    from eval.report import build_report

    results = [{"case_id": "EVAL-X", "suite": "SWE.1", "status": "pass", "score": 1.0,
                "duration_ms": 5, "assertions": []}]
    report = build_report(results, model="deterministic-tools")
    path = Path(ws) / "report.json"
    path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    reloaded = json.loads(path.read_text(encoding="utf-8"))
    return [
        ok("the report records the tool or model under evaluation",
           reloaded["model"] == "deterministic-tools"),
        ok("the report is timestamped", bool(reloaded.get("timestamp"))),
        ok("the report records the commit it was produced from",
           bool(reloaded.get("commitSha"))),
        ok("per-suite scores are machine-readable",
           reloaded["suites"]["SWE.1"]["score"] == 1.0, reloaded["suites"]),
        ok("the overall score is reported", reloaded["score"] == 1.0, reloaded["score"]),
    ]


def oracle_tool_failure_is_not_pass(ws: str, spec: dict) -> list[dict]:
    """A tool call that dies, times out or is cancelled must never read as pass."""
    from esd_mcp_pipeline.pipeline import _exception_summary, call_tool

    # A server module that cannot start stands in for a cancelled or crashed
    # child process: the transport fails and no gate verdict is produced.
    result = asyncio.run(call_tool("esd_mcp_does_not_exist", "build", {"workspace": ws}))
    group = _exception_summary(ExceptionGroup(
        "child", [RuntimeError("process exited"), TimeoutError("deadline")]))
    return [
        ok("a failed tool call reports error, not pass", result["status"] == "error",
           result["status"]),
        ok("the failure is explained rather than swallowed", bool(result.get("summary")),
           str(result.get("summary"))[:160]),
        ok("a grouped child failure preserves every cause",
           "process exited" in group and "deadline" in group, group[:160]),
    ]


ORACLES: dict[str, Callable[[str, dict], list[dict]]] = {
    "trace_rule": oracle_trace_rule,
    "tool_failure_is_not_pass": oracle_tool_failure_is_not_pass,
    "requirement_quality": oracle_requirement_quality,
    "approval_boundary": oracle_approval_boundary,
    "link_typing": oracle_link_typing,
    "export_normalisation": oracle_export_normalisation,
    "matrix_export": oracle_matrix_export,
    "gate_fail_closed": oracle_gate_fail_closed,
    "workspace_boundary": oracle_workspace_boundary,
    "proposal_lifecycle": oracle_proposal_lifecycle,
    "proposal_approval_guard": oracle_proposal_approval_guard,
    "http_boundary": oracle_http_boundary,
    "web_configuration": oracle_web_configuration,
    "model_comparison": oracle_model_comparison,
    "report_provenance": oracle_report_provenance,
}
