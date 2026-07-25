"""
Stdio entry point for running the Bandcamp MCP server locally
(e.g. launched directly by Claude Code / Claude Desktop).

Reuses the tool definitions from src.server_remote, but talks
JSON-RPC over stdin/stdout instead of HTTP/SSE.
"""
import asyncio
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp.server.stdio import stdio_server

from src.server_remote import app, init_bandcamp_client


async def run():
    init_bandcamp_client()
    async with stdio_server() as (read_stream, write_stream):
        await app.run(
            read_stream, write_stream, app.create_initialization_options()
        )


if __name__ == "__main__":
    asyncio.run(run())
