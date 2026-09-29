"""Authenticated, origin-restricted MCP HTTP gateway for a single mounted workspace."""
from __future__ import annotations

import importlib
import inspect
import os
import secrets
from pathlib import Path

from esd_mcp_common import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from starlette.responses import JSONResponse

MODULES = ["build", "analyze", "test", "coverage", "trace", "reqs", "docs",
           "pipeline", "sim", "hil"]


class AccessBoundary:
    def __init__(self, app, token: str, origins: set[str], hosts: set[str]):
        self.app, self.token, self.origins, self.hosts = app, token, origins, hosts

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        headers = {k.decode().lower(): v.decode() for k, v in scope.get("headers", [])}
        if headers.get("host", "") not in self.hosts:
            return await JSONResponse({"error": "Invalid host"}, status_code=403)(scope, receive, send)
        if headers.get("origin") and headers["origin"] not in self.origins:
            return await JSONResponse({"error": "Invalid origin"}, status_code=403)(scope, receive, send)
        if scope.get("path") == "/healthz":
            return await JSONResponse({"status": "ok"})(scope, receive, send)
        credential = headers.get("authorization", "")
        if not secrets.compare_digest(credential.encode(), ("Bearer "+self.token).encode()):
            return await JSONResponse({"error": "Authentication required"}, status_code=401)(scope, receive, send)
        return await self.app(scope, receive, send)


def create_app():
    token_file = os.environ.get("ESD_MCP_TOKEN_FILE")
    token = Path(token_file).read_text().strip() if token_file else os.environ.get("ESD_MCP_TOKEN", "")
    if len(token) < 32:
        raise RuntimeError("Set ESD_MCP_TOKEN_FILE or ESD_MCP_TOKEN to a random token of at least 32 characters")
    if not os.environ.get("ESD_WORKSPACE_ROOT"):
        raise RuntimeError("ESD_WORKSPACE_ROOT is required for HTTP")
    root = Path(os.environ["ESD_WORKSPACE_ROOT"]).resolve(strict=True)
    if not root.is_dir():
        raise RuntimeError("Workspace root must be a directory")
    hosts = set(os.environ.get("ESD_MCP_HOSTS", "127.0.0.1:8090,localhost:8090,mcp:8090").split(","))
    origins = set(os.environ.get("ESD_MCP_ORIGINS", "http://127.0.0.1:3000,http://localhost:3000").split(","))
    gateway = MCPServer("esd-mcp-gateway", version="0.1.0")
    for domain in MODULES:
        module = importlib.import_module(f"esd_mcp_{domain}.server")
        for name, function in vars(module).items():
            if inspect.iscoroutinefunction(function) and function.__module__ == module.__name__ and hasattr(function, "__wrapped__"):
                gateway.tool(name=domain+"__"+name)(function)
    app = gateway.streamable_http_app(json_response=True, stateless_http=True, host="0.0.0.0",
                                      transport_security=TransportSecuritySettings(
                                          enable_dns_rebinding_protection=True,
                                          allowed_hosts=list(hosts), allowed_origins=list(origins)))
    return AccessBoundary(app, token, origins, hosts)


def main():
    import uvicorn
    uvicorn.run(create_app(), host=os.environ.get("ESD_MCP_BIND", "127.0.0.1"), port=8090, log_level="info")

if __name__ == "__main__":
    main()
