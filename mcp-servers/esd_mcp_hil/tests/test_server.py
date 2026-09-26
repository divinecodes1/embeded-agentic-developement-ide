"""Contract tests for esd-mcp-hil server."""
import json
import pytest
import tempfile
from pathlib import Path
from esd_mcp_hil.server import get_hil_report, list_targets


@pytest.mark.asyncio
async def test_get_hil_report_not_found():
    with tempfile.TemporaryDirectory() as ws:
        (Path(ws) / "evidence").mkdir()
        result = await get_hil_report(workspace=ws)
    data = json.loads(result)
    assert data["status"] == "not_found"


@pytest.mark.asyncio
async def test_get_hil_report_returns_latest():
    with tempfile.TemporaryDirectory() as ws:
        evidence_dir = Path(ws) / "evidence"
        evidence_dir.mkdir()
        report_content = json.dumps({
            "status": "pass", "target": "esp32s3",
            "passed": 5, "failed": 0,
        })
        (evidence_dir / "hil-report-aabbccdd.json").write_text(report_content)
        result = await get_hil_report(workspace=ws)
    data = json.loads(result)
    assert data["status"] == "pass"
    assert data["passed"] == 5


@pytest.mark.asyncio
async def test_list_targets_returns_list():
    # list_targets probes tools; they won't be present in CI — verify shape only
    result = await list_targets()
    data = json.loads(result)
    assert isinstance(data, list)
