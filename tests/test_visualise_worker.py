"""Tests for the visualise layout worker route."""

from __future__ import annotations

import httpx
from mcp.server.mcpserver import MCPServer
import pytest

from mcp_memory.server import build_http_app
from mcp_memory.visualise import register_visualise_routes


@pytest.fixture
def client(store) -> httpx.AsyncClient:
    mcp = MCPServer("test")
    register_visualise_routes(mcp, lambda: store)
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=build_http_app(mcp)), base_url="http://test")


@pytest.mark.anyio
async def test_serves_the_layout_worker_the_app_starts(client: httpx.AsyncClient) -> None:
    app = (await client.get("/visualise/app.js")).text
    resp = await client.get("/visualise/worker.js")
    assert resp.status_code == 200
    assert "javascript" in resp.headers["content-type"]
    assert 'new Worker("/visualise/worker.js")' in app
    assert "alphaMin" in resp.text
    assert "alphaMin" not in app
