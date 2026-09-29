"""Regression specifications: insufficient evidence must never produce a green gate."""
import json
import subprocess
from pathlib import Path

import pytest


@pytest.mark.asyncio
async def test_analysis_process_failure_without_parsed_findings_is_not_pass(tmp_path, monkeypatch):
    from esd_mcp_analyze import server

    (tmp_path / "src").mkdir()
    (tmp_path / "src/module.c").write_text("int value(void) { return 1; }\n")
    monkeypatch.setattr(server.shutil, "which", lambda _: "/tools/cppcheck")
    monkeypatch.setattr(server.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a[0], 2, "", "internal error"))
    result = json.loads(await server.misra_check(files=["src/module.c"], workspace=str(tmp_path)))
    assert result["status"] != "pass", "A crashed analyzer is not a clean analysis."


@pytest.mark.asyncio
async def test_unit_success_without_junit_is_not_pass(tmp_path, monkeypatch):
    from esd_mcp_test import server

    monkeypatch.setattr(server.shutil, "which", lambda _: "/tools/ceedling")
    monkeypatch.setattr(server.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a[0], 0, "No test evidence", ""))
    result = json.loads(await server.run_unit_tests(workspace=str(tmp_path)))
    assert result["status"] != "pass", "Exit zero without any observed tests cannot pass G3."


@pytest.mark.asyncio
@pytest.mark.parametrize("xml", [
    '<testsuite tests="0" failures="0"/>',
    '<testsuite tests="1" failures="0" skipped="1"><testcase name="skipped"><skipped/></testcase></testsuite>',
])
async def test_empty_or_all_skipped_unit_suite_is_not_pass(tmp_path, monkeypatch, xml):
    from esd_mcp_test import server

    monkeypatch.setattr(server.shutil, "which", lambda _: "/tools/ceedling")

    def execute(*args, **kwargs):
        path = tmp_path / "build/ceedling/artifacts/unit.xml"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(xml)
        return subprocess.CompletedProcess(args[0], 0, "", "")

    monkeypatch.setattr(server.subprocess, "run", execute)
    result = json.loads(await server.run_unit_tests(workspace=str(tmp_path)))
    assert result["status"] != "pass", "A suite must execute at least one passing test."


@pytest.mark.asyncio
async def test_coverage_process_failure_cannot_pass_even_with_report(tmp_path, monkeypatch):
    from esd_mcp_coverage import server

    monkeypatch.setattr(server.shutil, "which", lambda _: "/tools/gcovr")

    def execute(command, **kwargs):
        if "--json" in command:
            report = Path(command[command.index("--json") + 1])
            report.parent.mkdir(parents=True, exist_ok=True)
            report.write_text(json.dumps({"line_percent": 100, "branch_percent": 100, "files": []}))
        return subprocess.CompletedProcess(command, 2, "", "gcov failed")

    monkeypatch.setattr(server.subprocess, "run", execute)
    result = json.loads(await server.report(workspace=str(tmp_path)))
    assert result["status"] != "pass", "Partial coverage output cannot hide gcovr failure."


@pytest.mark.asyncio
async def test_missing_coverage_tool_is_not_pass(tmp_path, monkeypatch):
    from esd_mcp_coverage import server

    monkeypatch.setattr(server.shutil, "which", lambda _: None)
    result = json.loads(await server.report(workspace=str(tmp_path)))
    assert result["status"] != "pass"


def graph():
    return {
        "SHUC_001": {"id": "SHUC_001", "type": "SHUC", "links": {}},
        "SWRQ_001": {"id": "SWRQ_001", "type": "SWRQ", "links": {"derives_from": ["SHUC_001"]}},
        "SWA_001": {"id": "SWA_001", "type": "SWA", "links": {"satisfies": ["SWRQ_001"]}},
        "DD_001": {"id": "DD_001", "type": "DD", "links": {"refines": ["SWA_001"]}},
        "UT_001": {"id": "UT_001", "type": "UT", "links": {"verifies": ["DD_001"]}},
    }


def write_graph(workspace, needs):
    (workspace / "needs").mkdir(exist_ok=True)
    (workspace / "needs/needs.json").write_text(json.dumps({"needs": needs}))
    (workspace / "src").mkdir(exist_ok=True)
    (workspace / "src/module.c").write_text("/* @implements DD_001 */\nint value(void) { return 1; }\n")
    (workspace / "tests/unit").mkdir(parents=True, exist_ok=True)
    (workspace / "tests/unit/test_module.c").write_text("/* @verifies DD_001 */\nvoid test_value(void) {}\n")


@pytest.mark.asyncio
async def test_empty_trace_graph_is_not_pass(tmp_path):
    from esd_mcp_trace.server import gap_report

    write_graph(tmp_path, {})
    result = json.loads(await gap_report(workspace=str(tmp_path)))
    assert result["status"] != "pass", "An empty graph does not prove trace completeness."


@pytest.mark.asyncio
async def test_changed_id_filter_preserves_supporting_graph(tmp_path):
    from esd_mcp_trace.server import gap_report

    write_graph(tmp_path, graph())
    result = json.loads(await gap_report(workspace=str(tmp_path), changed_ids=["SWRQ_001"]))
    assert not any(v["rule"] == "R2" for v in result["violations"]), "SWA links must survive changed-ID filtering."


@pytest.mark.asyncio
@pytest.mark.parametrize("target", ["SHUC_MISSING", "DD_001"])
async def test_r1_requires_existing_stakeholder_target(tmp_path, target):
    from esd_mcp_trace.server import gap_report

    needs = graph()
    needs["SWRQ_001"]["links"]["derives_from"] = [target]
    write_graph(tmp_path, needs)
    result = json.loads(await gap_report(workspace=str(tmp_path)))
    assert any(v["rule"] == "R1" for v in result["violations"]), "A nonempty but invalid link is not a valid upward trace."


@pytest.mark.asyncio
async def test_r4_requires_code_implementation(tmp_path):
    from esd_mcp_trace.server import gap_report

    write_graph(tmp_path, graph())
    (tmp_path / "src/module.c").write_text("int value(void) { return 1; }\n")
    result = json.loads(await gap_report(workspace=str(tmp_path)))
    assert any(v["rule"] == "R4" and v["item_id"] == "DD_001" for v in result["violations"])


@pytest.mark.asyncio
async def test_r4_requires_unit_test_trace(tmp_path):
    from esd_mcp_trace.server import gap_report

    needs = graph()
    del needs["UT_001"]
    write_graph(tmp_path, needs)
    (tmp_path / "tests/unit/test_module.c").write_text("void test_value(void) {}\n")
    result = json.loads(await gap_report(workspace=str(tmp_path)))
    assert any(v["rule"] == "R4" and v["item_id"] == "DD_001" for v in result["violations"])


@pytest.mark.asyncio
async def test_sphinx_versioned_export_does_not_silently_become_empty(tmp_path):
    from esd_mcp_trace.server import gap_report

    needs = graph()
    needs["SWRQ_001"]["links"]["derives_from"] = []
    write_graph(tmp_path, needs)
    (tmp_path / "needs/needs.json").write_text(json.dumps({"current_version": "1.0", "versions": {"1.0": {"needs": needs}}}))
    result = json.loads(await gap_report(workspace=str(tmp_path)))
    assert result["status"] != "pass", "Versioned Sphinx data must be parsed, not silently accepted as empty."


@pytest.mark.asyncio
async def test_agent_cannot_create_approved_requirement(tmp_path):
    from esd_mcp_reqs.server import create_need

    result = json.loads(await create_need(workspace=str(tmp_path), need_type="SWRQ", title="The system shall validate a packet", description="Reject invalid CRC.", status="approved"))
    assert result["status"] in ("error", "fail"), "Human approval cannot be fabricated through an agent tool."
    assert not list((tmp_path / "needs").glob("*.rst")), "Rejected approval must not mutate artifacts."
