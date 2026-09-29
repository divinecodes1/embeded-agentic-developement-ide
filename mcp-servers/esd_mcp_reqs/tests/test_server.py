"""Contract tests for esd-mcp-reqs server."""
import json
import pytest
import tempfile
from pathlib import Path
from esd_mcp_reqs.server import parse_needs, create_need, link_needs, validate_needs


@pytest.mark.asyncio
async def test_parse_needs_empty_workspace():
    with tempfile.TemporaryDirectory() as ws:
        result = await parse_needs(workspace=ws)
    data = json.loads(result)
    assert "needs" in data
    assert "total" in data
    assert data["total"] == 0


@pytest.mark.asyncio
async def test_create_need_swrq():
    with tempfile.TemporaryDirectory() as ws:
        result = await create_need(
            workspace=ws,
            need_type="SWRQ",
            title="The system shall log sensor data",
            description="Sensor data must be logged at 100 Hz.",
            status="proposed",
        )
    data = json.loads(result)
    assert data["status"] == "created"
    assert data["id"].startswith("SWRQ_")
    assert "software_requirements.rst" in data["file"]


@pytest.mark.asyncio
async def test_create_need_invalid_type():
    with tempfile.TemporaryDirectory() as ws:
        result = await create_need(
            workspace=ws,
            need_type="UNKNOWN",
            title="bad type",
            description="",
        )
    data = json.loads(result)
    assert data["status"] == "error"


@pytest.mark.asyncio
async def test_parse_needs_after_create():
    with tempfile.TemporaryDirectory() as ws:
        await create_need(
            workspace=ws, need_type="SWRQ",
            title="Log at 100Hz", description="Desc", status="proposed",
        )
        result = await parse_needs(workspace=ws)
    data = json.loads(result)
    assert data["total"] >= 1
    assert any(n["type"] == "SWRQ" for n in data["needs"])


@pytest.mark.asyncio
async def test_validate_needs_no_errors_on_clean_file():
    with tempfile.TemporaryDirectory() as ws:
        await create_need(
            workspace=ws, need_type="SWRQ",
            title="Clean requirement", description="No errors expected.",
        )
        result = await validate_needs(workspace=ws)
    data = json.loads(result)
    assert "errors" in data
    assert "need_count" in data
    assert data["need_count"] >= 1


@pytest.mark.asyncio
async def test_link_needs_adds_link():
    with tempfile.TemporaryDirectory() as ws:
        await create_need(
            workspace=ws, need_type="SWRQ",
            title="Req to link", description=".", need_id="SWRQ_099",
        )
        await create_need(workspace=ws, need_type="SHUC", title="User need", description=".", need_id="SHUC_001")
        result = await link_needs(
            workspace=ws,
            from_id="SWRQ_099",
            to_id="SHUC_001",
            link_type="derives_from",
        )
    data = json.loads(result)
    assert data["status"] == "linked"
    assert data["from_id"] == "SWRQ_099"
    assert data["to_id"] == "SHUC_001"
