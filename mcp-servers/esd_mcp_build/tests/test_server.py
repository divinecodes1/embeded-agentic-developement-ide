"""Contract tests for esd-mcp-build server.

These tests verify the tool schemas and output shapes — they do NOT run real
CMake (that requires the toolchain container). They mock subprocess calls.
"""
import json
import pytest
from unittest.mock import patch, MagicMock
from esd_mcp_build.server import configure, build, clean


@pytest.mark.asyncio
async def test_configure_returns_gate_result_schema(tmp_path):
    """configure() must return a GateResult-shaped JSON object."""
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="-- Configuring done\n", stderr="")
        result = await configure(workspace=str(tmp_path), preset="host-test")
    data = json.loads(result)
    assert "status" in data
    assert "summary" in data
    assert "duration_ms" in data
    assert "tool_versions" in data


@pytest.mark.asyncio
async def test_configure_fail_on_nonzero_returncode(tmp_path):
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=1, stdout="", stderr="CMake Error")
        result = await configure(workspace=str(tmp_path), preset="host-test")
    data = json.loads(result)
    assert data["status"] == "fail"


@pytest.mark.asyncio
async def test_build_pass_on_zero_returncode(tmp_path):
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="Build complete", stderr="")
        result = await build(workspace=str(tmp_path), build_dir="build/host")
    data = json.loads(result)
    assert data["status"] == "pass"


@pytest.mark.asyncio
async def test_clean_returns_valid_schema(tmp_path):
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(returncode=0, stdout="", stderr="")
        result = await clean(workspace=str(tmp_path))
    data = json.loads(result)
    assert data["status"] in ("pass", "fail", "error")
