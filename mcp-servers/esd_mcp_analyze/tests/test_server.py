"""Contract tests for esd-mcp-analyze server."""
import json
import pytest
from unittest.mock import patch, MagicMock
from esd_mcp_analyze.server import misra_check, clang_tidy


@pytest.mark.asyncio
async def test_misra_check_returns_required_fields():
    with patch("subprocess.run") as mock_run, patch("shutil.which", return_value="/usr/bin/cppcheck"):
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        result = await misra_check(files=["src/packet.c"], workspace="/tmp")
    data = json.loads(result)
    for field in ("status", "new_findings", "total_findings", "findings", "tool_versions", "duration_ms"):
        assert field in data, f"Missing field: {field}"


@pytest.mark.asyncio
async def test_misra_check_not_found_returns_error():
    with patch("shutil.which", return_value=None):
        result = await misra_check(files=["src/packet.c"], workspace="/tmp")
    data = json.loads(result)
    assert data["status"] == "error"


@pytest.mark.asyncio
async def test_findings_parsed_from_cppcheck_output():
    output = "src/packet.c:10:error:nullPointer:Possible null pointer dereference\n"
    with patch("subprocess.run") as mock_run, patch("shutil.which", return_value="/usr/bin/cppcheck"):
        mock_run.return_value = MagicMock(returncode=1, stdout=output, stderr="")
        result = await misra_check(files=["src/packet.c"], workspace="/tmp")
    data = json.loads(result)
    assert data["status"] == "fail"
    assert data["new_findings"] >= 1
