"""Contract tests for esd-mcp-test server."""
import json
import pytest
from unittest.mock import patch, MagicMock
from esd_mcp_test.server import run_unit_tests


@pytest.mark.asyncio
async def test_run_unit_tests_schema():
    with patch("subprocess.run") as mock_run, patch("shutil.which", return_value="/usr/bin/ceedling"):
        mock_run.return_value = MagicMock(returncode=0, stdout="All tests passed", stderr="")
        result = await run_unit_tests(workspace="/tmp", framework="ceedling")
    data = json.loads(result)
    for field in ("status", "passed", "failed", "skipped", "failures", "tool_versions", "duration_ms"):
        assert field in data


@pytest.mark.asyncio
async def test_run_unit_tests_unknown_framework():
    result = await run_unit_tests(workspace="/tmp", framework="unknown_fw")
    data = json.loads(result)
    assert data["status"] == "error"
