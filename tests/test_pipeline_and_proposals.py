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
