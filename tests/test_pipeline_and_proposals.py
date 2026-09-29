import hashlib
import json
from pathlib import Path
import pytest
from esd_mcp_pipeline import pipeline, proposals
from esd_mcp_common.runtime import source_hash

@pytest.mark.asyncio
async def test_pipeline_rejects_empty_selection(tmp_path):
    with pytest.raises(ValueError):
        await pipeline.run_pipeline(str(tmp_path), active_gates=[])

@pytest.mark.asyncio
async def test_pipeline_subset_is_partial_never_complete(tmp_path, monkeypatch):
    async def passed(*args): return {"status": "pass", "summary": "fixture"}
    monkeypatch.setattr(pipeline, "execute_gate", passed)
    result = await pipeline.run_pipeline(str(tmp_path), active_gates=["G1"])
    assert result.status == "partial"

@pytest.mark.asyncio
async def test_pipeline_stops_and_records_skipped_gates(tmp_path, monkeypatch):
    visited = []
    async def fail(gid, *args):
        visited.append(gid)
        return {"status": "fail", "summary": "compiler error"}
    monkeypatch.setattr(pipeline, "execute_gate", fail)
    result = await pipeline.run_pipeline(str(tmp_path))
    assert result.status == "fail"
    assert visited == ["G1"]
    assert result.gates["G4"]["status"] == "skipped"

@pytest.mark.asyncio
async def test_pipeline_detects_source_changes_during_verification(tmp_path, monkeypatch):
    (tmp_path/"src").mkdir()
    async def changed(*args):
        (tmp_path/"src/change.c").write_text("int changed;\n")
        return {"status": "pass"}
    monkeypatch.setattr(pipeline, "execute_gate", changed)
    result = await pipeline.run_pipeline(str(tmp_path))
    assert result.status == "fail"
    assert "source_integrity" in result.gates

@pytest.mark.asyncio
async def test_g1_configures_then_builds(tmp_path, monkeypatch):
    calls = []
    async def capture(module, name, args):
        calls.append(name)
        return {"status": "pass"}
    monkeypatch.setattr(pipeline, "call_tool", capture)
    await pipeline.execute_gate("G1", str(tmp_path), {}, "M1")
    assert calls == ["configure", "build"]

@pytest.mark.asyncio
async def test_g5_requires_proof_harness(tmp_path):
    result = await pipeline.execute_gate("G5", str(tmp_path), {}, "M3")
    assert result["status"] == "fail"

@pytest.mark.parametrize("name", ["../outside.c", "/outside.c", "src/../../bad.c", "src\\bad.c", ".github/workflows/ci.yml", "src/hal/include/hal.h"])
def test_proposal_path_restrictions(tmp_path, name):
    with pytest.raises(ValueError):
        proposals.stage_proposal(str(tmp_path), "code", [{"path": name, "content": "x"}],
                                 "test-model", "test-version", "test-prompt", source_hash(tmp_path))

def test_staging_keeps_original_untouched_and_records_hash(tmp_path):
    (tmp_path/"src").mkdir()
    original = b"int value(void) { return 1; }\n"
    (tmp_path/"src/value.c").write_bytes(original)
    result = proposals.stage_proposal(str(tmp_path), "code", [{"path": "src/value.c", "content": "int value(void) { return 2; }\n"}],
                                      "model", "version", "prompt", source_hash(tmp_path))
    assert (tmp_path/"src/value.c").read_bytes() == original
    assert result["files"][0]["beforeHash"] == hashlib.sha256(original).hexdigest()
    assert result["decision"] is None
    assert Path(result["patchPath"]).is_file()

def test_agent_proposal_cannot_invent_approval(tmp_path):
    with pytest.raises(ValueError, match="approval"):
        proposals.stage_proposal(str(tmp_path), "swrq", [{"path": "needs/software_requirements.rst",
          "content": ".. sw_requirement:: New requirement\n   :id: SWRQ_001\n   :status: approved\n\n   Shall work.\n"}],
          "model", "version", "prompt", source_hash(tmp_path))

def test_stale_proposal_is_rejected(tmp_path):
    before = source_hash(tmp_path)
    (tmp_path/"src").mkdir()
    (tmp_path/"src/new.c").write_text("int new_value;\n")
    with pytest.raises(ValueError, match="changed"):
        proposals.stage_proposal(str(tmp_path), "code", [{"path": "src/value.c", "content": "int x;"}],
                                  "model", "version", "prompt", before)

def test_mount_source_is_unchanged_without_a_containerised_gateway(tmp_path, monkeypatch):
    monkeypatch.delenv("ESD_HOST_WORKSPACE", raising=False)
    monkeypatch.setenv("ESD_WORKSPACE_ROOT", str(tmp_path))
    assert proposals._mount_source(tmp_path / "evidence") == str(tmp_path / "evidence")

def test_mount_source_maps_the_staged_workspace_onto_the_host(tmp_path, monkeypatch):
    staged = tmp_path / "evidence" / "proposals" / "abc" / "workspace"
    staged.mkdir(parents=True)
    monkeypatch.setenv("ESD_WORKSPACE_ROOT", str(tmp_path))
    monkeypatch.setenv("ESD_HOST_WORKSPACE", "/host/project/")
    assert proposals._mount_source(staged) == "/host/project/evidence/proposals/abc/workspace"

def test_mount_source_refuses_a_path_outside_the_workspace_root(tmp_path, monkeypatch):
    outside = tmp_path.parent / "elsewhere"
    outside.mkdir(exist_ok=True)
    monkeypatch.setenv("ESD_WORKSPACE_ROOT", str(tmp_path))
    monkeypatch.setenv("ESD_HOST_WORKSPACE", "/host/project")
    with pytest.raises(ValueError):
        proposals._mount_source(outside)

@pytest.mark.asyncio
async def test_g3_requests_instrumented_tests_so_g4_has_data(tmp_path, monkeypatch):
    """G4 reads .gcda that only an instrumented run produces, and nothing else
    in the portal path runs Ceedling — so G3 must ask for coverage itself."""
    seen = {}
    async def record(module, name, arguments):
        seen[name] = arguments
        return {"status": "pass", "summary": "fixture"}
    monkeypatch.setattr(pipeline, "call_tool", record)
    await pipeline.execute_gate("G3", str(tmp_path), {}, "M1")
    assert seen["run_unit_tests"]["coverage"] is True

@pytest.mark.asyncio
async def test_g3_coverage_can_be_turned_off_per_workspace(tmp_path, monkeypatch):
    seen = {}
    async def record(module, name, arguments):
        seen[name] = arguments
        return {"status": "pass", "summary": "fixture"}
    monkeypatch.setattr(pipeline, "call_tool", record)
    await pipeline.execute_gate("G3", str(tmp_path), {"G3": {"coverage": False}}, "M1")
    assert seen["run_unit_tests"]["coverage"] is False

@pytest.mark.asyncio
async def test_unit_tests_select_the_ceedling_suite_from_coverage(tmp_path, monkeypatch):
    from esd_mcp_test import server as test_server
    calls = []
    monkeypatch.setattr(test_server.shutil, "which", lambda name: "/usr/bin/" + name)
    def fake_run(cmd, **kwargs):
        calls.append(cmd)
        class R:
            returncode, stdout, stderr = 0, "", ""
        return R()
    monkeypatch.setattr(test_server.subprocess, "run", fake_run)
    await test_server.run_unit_tests(workspace=str(tmp_path), framework="ceedling", coverage=True)
    await test_server.run_unit_tests(workspace=str(tmp_path), framework="ceedling")
    # tool_version() also shells out to `ceedling --version`; keep the suite runs.
    suites = [c[1] for c in calls if len(c) > 1 and c[1].startswith(("gcov:", "test:"))]
    assert suites == ["gcov:all", "test:all"]


# ── SWE.5 / SWE.6 phases ──────────────────────────────────────────────────────

@pytest.mark.parametrize("phase,name", [
    ("itest", "tests/integration/it_SWA_001_pipeline.c"),
    ("itest", "needs/integration_tests.rst"),
    ("qtest", "tests/qualification/qt_SHUC_001_logging.c"),
    ("qtest", "needs/qualification_tests.rst"),
])
def test_integration_and_qualification_phases_accept_their_own_artifacts(tmp_path, phase, name):
    Path(tmp_path, name).parent.mkdir(parents=True, exist_ok=True)
    report = proposals.stage_proposal(
        str(tmp_path), phase, [{"path": name, "content": "/* x */\n"}],
        "test-model", "test-version", "test-prompt", source_hash(tmp_path))
    assert report["phase"] == phase
    assert [f["path"] for f in report["files"]] == [name]


@pytest.mark.parametrize("phase,name", [
    # esd_mcp_sim executes these, so a model must never be able to write one.
    ("itest", "tests/integration/scenarios/evil.sh"),
    ("itest", "tests/integration/scenarios/evil.c"),
    # Phases stay inside their own scope.
    ("itest", "src/packet.c"),
    ("qtest", "tests/integration/it_SWA_001.c"),
    ("itest", "tests/qualification/qt_SHUC_001.c"),
    ("code", "tests/integration/it_SWA_001.c"),
    ("unittest", "tests/qualification/qt_SHUC_001.c"),
])
def test_phase_scope_is_enforced_for_the_new_phases(tmp_path, phase, name):
    with pytest.raises(ValueError):
        proposals.stage_proposal(str(tmp_path), phase, [{"path": name, "content": "x"}],
                                 "test-model", "test-version", "test-prompt", source_hash(tmp_path))


def test_every_phase_has_a_verification_gate_mapping():
    """A phase that stages files but maps to no gate would be unverifiable."""
    import inspect
    source = inspect.getsource(proposals.verify_proposal)
    for phase in proposals.PHASE_PATHS:
        assert f'"{phase}":' in source, f"{phase} has no gate mapping in verify_proposal"


def test_scenario_directory_is_refused_by_name_not_only_by_suffix():
    assert "tests/integration/scenarios/" in proposals.FORBIDDEN_DIRS
    assert not proposals._allowed("itest", "tests/integration/scenarios/run.c")
