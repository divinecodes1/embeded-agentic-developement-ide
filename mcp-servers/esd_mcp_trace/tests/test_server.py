"""Contract tests for esd-mcp-trace server."""
import json
import pytest
from esd_mcp_trace.server import gap_report, matrix_export


@pytest.mark.asyncio
async def test_gap_report_no_needs_json_returns_r0_violation(tmp_path):
    result = await gap_report(workspace=str(tmp_path))
    data = json.loads(result)
    assert data["status"] == "fail"
    assert len(data["violations"]) >= 1
    assert data["violations"][0]["rule"] == "R0"


@pytest.mark.asyncio
async def test_gap_report_schema(tmp_path):
    result = await gap_report(workspace=str(tmp_path))
    data = json.loads(result)
    for field in ("status", "violations", "tool_versions", "duration_ms"):
        assert field in data


@pytest.mark.asyncio
async def test_matrix_export_returns_dict(tmp_path):
    result = await matrix_export(workspace=str(tmp_path))
    data = json.loads(result)
    assert isinstance(data, dict)
