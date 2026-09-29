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


@pytest.mark.asyncio
async def test_configure_discards_stale_cache_and_retries(tmp_path):
    """A cache from another source dir is deleted and the preset retried once."""
    binary_dir = tmp_path / "build" / "host"
    (binary_dir / "CMakeFiles").mkdir(parents=True)
    (binary_dir / "CMakeCache.txt").write_text("CMAKE_HOME_DIRECTORY:INTERNAL=/elsewhere\n")
    stale = (
        f"CMake Error: The current CMakeCache.txt directory {binary_dir.as_posix()}"
        "/CMakeCache.txt is different than the directory /elsewhere/build/host "
        "where CMakeCache.txt was created."
    )
    with patch("subprocess.run") as mock_run:
        mock_run.side_effect = [
            MagicMock(returncode=1, stdout="", stderr=stale),
            MagicMock(returncode=0, stdout="-- Configuring done", stderr=""),
        ] + [MagicMock(returncode=0, stdout="x 1.0", stderr="")] * 8
        result = await configure(workspace=str(tmp_path), preset="host-test")
    data = json.loads(result)
    assert data["status"] == "pass"
    assert "discarded a stale CMake cache" in data["summary"]
    assert not (binary_dir / "CMakeCache.txt").exists()
    assert not (binary_dir / "CMakeFiles").exists()


@pytest.mark.asyncio
async def test_configure_does_not_retry_on_an_ordinary_failure(tmp_path):
    """Only the unrecoverable cache mismatch triggers the retry."""
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = MagicMock(
            returncode=1, stdout="", stderr="CMake Error: syntax error in CMakeLists.txt"
        )
        result = await configure(workspace=str(tmp_path), preset="host-test")
    data = json.loads(result)
    assert data["status"] == "fail"
    assert "discarded" not in data["summary"]
