"""Contract tests for esd-mcp-coverage server."""
import json
import pytest
from unittest.mock import patch, MagicMock
from esd_mcp_coverage.server import report


@pytest.mark.asyncio
async def test_report_schema(tmp_path):
    with patch("subprocess.run") as mock_run, patch("shutil.which", return_value="/usr/bin/gcovr"):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        result = await report(workspace=str(tmp_path))
    data = json.loads(result)
    for field in ("status", "line_pct", "branch_pct", "uncovered", "tool_versions", "duration_ms",
                  "line_threshold", "branch_threshold"):
        assert field in data


@pytest.mark.asyncio
async def test_report_not_found_returns_error(tmp_path):
    with patch("shutil.which", return_value=None):
        result = await report(workspace=str(tmp_path))
    data = json.loads(result)
    assert data["status"] == "error"
