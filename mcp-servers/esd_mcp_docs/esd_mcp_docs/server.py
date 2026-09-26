"""
esd-mcp-docs — ESD AI MCP server stub.
Full implementation in milestone: M3.
"""
from mcp.server import Server
from mcp.server.stdio import stdio_server

SERVER_NAME = "esd-mcp-docs"
app = Server(SERVER_NAME)

def main() -> None:
    import asyncio
    asyncio.run(stdio_server(app))

if __name__ == "__main__":
    main()
