"""Contract tests for esd-mcp-sim server."""
import json
import pytest
import tempfile
from pathlib import Path
from esd_mcp_sim.server import list_scenarios, check_sim_coverage


@pytest.mark.asyncio
async def test_list_scenarios_empty_workspace():
    with tempfile.TemporaryDirectory() as ws:
        result = await list_scenarios(workspace=ws)
    data = json.loads(result)
    assert isinstance(data, list)


@pytest.mark.asyncio
async def test_list_scenarios_finds_sh_files():
    with tempfile.TemporaryDirectory() as ws:
        scenario_dir = Path(ws) / "tests" / "integration" / "scenarios"
        scenario_dir.mkdir(parents=True)
        (scenario_dir / "test_native.sh").write_text("#!/bin/bash\necho SWA_001:PASS\n")
        result = await list_scenarios(workspace=ws)
    data = json.loads(result)
    assert len(data) == 1
    assert data[0]["name"] == "test_native"
    assert data[0]["backend"] == "native"


@pytest.mark.asyncio
async def test_check_sim_coverage_no_traces():
    with tempfile.TemporaryDirectory() as ws:
        (Path(ws) / "evidence").mkdir()
        result = await check_sim_coverage(workspace=ws)
    data = json.loads(result)
    assert "covered" in data
    assert "total" in data
    assert "items" in data
