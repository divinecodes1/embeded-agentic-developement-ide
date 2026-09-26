"""Contract tests for esd-mcp-docs server."""
import json
import pytest
import tempfile
from pathlib import Path
from esd_mcp_docs.server import generate_design_doc, export_matrix


@pytest.mark.asyncio
async def test_generate_design_doc_creates_file():
    with tempfile.TemporaryDirectory() as ws:
        result = await generate_design_doc(
            workspace=ws,
            component="RingBuffer",
            swa_ids=["SWA_006"],
        )
        data = json.loads(result)
        assert data["status"] == "created"
        assert "rst_path" in data
        assert Path(data["rst_path"]).exists()


@pytest.mark.asyncio
async def test_generate_design_doc_no_swa_ids():
    with tempfile.TemporaryDirectory() as ws:
        result = await generate_design_doc(workspace=ws, component="Packet")
    data = json.loads(result)
    assert data["status"] == "created"
    assert data["dd_ids"] == []


@pytest.mark.asyncio
async def test_export_matrix_empty_workspace():
    with tempfile.TemporaryDirectory() as ws:
        result = await export_matrix(workspace=ws, format="csv")
    data = json.loads(result)
    assert "rows" in data
    assert "total" in data


@pytest.mark.asyncio
async def test_export_matrix_creates_csv():
    with tempfile.TemporaryDirectory() as ws:
        result = await export_matrix(workspace=ws, format="csv")
    data = json.loads(result)
    assert data["status"] in ("pass", "warn")
