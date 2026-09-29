import pytest
from starlette.testclient import TestClient
from esd_mcp_pipeline.http import create_app

@pytest.fixture
def gateway(tmp_path, monkeypatch):
    monkeypatch.setenv("ESD_WORKSPACE_ROOT", str(tmp_path))
    monkeypatch.setenv("ESD_MCP_TOKEN", "a"*40)
    monkeypatch.delenv("ESD_MCP_TOKEN_FILE", raising=False)
    with TestClient(create_app(), base_url="http://127.0.0.1:8090") as client:
        yield client

def test_health_has_no_sensitive_metadata(gateway):
    assert gateway.get("/healthz").json() == {"status": "ok"}

def test_mcp_requires_authentication(gateway):
    assert gateway.post("/mcp", json={}).status_code == 401

def test_mcp_rejects_foreign_origins(gateway):
    assert gateway.post("/mcp", json={}, headers={"Authorization": "Bearer "+"a"*40,
                         "Origin": "https://attacker.invalid"}).status_code == 403

def test_mcp_rejects_rebinding_host(gateway):
    assert gateway.get("/healthz", headers={"Host": "attacker.invalid"}).status_code == 403

def test_http_mcp_handshake(gateway):
    response = gateway.post("/mcp", headers={"Authorization": "Bearer "+"a"*40,
        "Accept": "application/json, text/event-stream"}, json={"jsonrpc": "2.0", "id": 1,
        "method": "initialize", "params": {"protocolVersion": "2024-11-05", "capabilities": {},
        "clientInfo": {"name": "test", "version": "1"}}})
    assert response.status_code == 200
    assert "result" in response.json()
