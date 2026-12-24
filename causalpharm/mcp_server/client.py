"""Live MCP Client Bridge for CausalPharm-Sandbox.

Connects to the CausalPharm MCP server over Streamable HTTP (`http://127.0.0.1:8080/mcp`),
falls back cleanly to in-process MCPServer `call_tool` dispatch if no remote server URL is
configured or reachable, and reports live per-tool health diagnostics.
"""

from __future__ import annotations

import asyncio
import json
import os
import time
from typing import Any, Dict, List, Optional

import httpx

from causalpharm.mcp_server.server import mcp as local_mcp_server

DEFAULT_MCP_HTTP_URL = os.environ.get("CAUSALPHARM_MCP_URL", "http://127.0.0.1:8080/mcp")


def _build_local_httpx_client(**kwargs: Any) -> httpx.AsyncClient:
    """Create an AsyncClient with trust_env=False so localhost MCP traffic bypasses any HTTP_PROXY."""
    kwargs.setdefault("trust_env", False)
    kwargs.setdefault("timeout", httpx.Timeout(30.0))
    return httpx.AsyncClient(**kwargs)


async def _call_remote_mcp_http(
    mcp_url: str,
    tool_name: str,
    arguments: Dict[str, Any],
) -> Dict[str, Any]:
    """Invoke an MCP tool over real Streamable HTTP MCP protocol (JSON-RPC 2.0)."""
    async with _build_local_httpx_client() as client:
        # 1. MCP JSON-RPC initialize
        init_payload = {
            "jsonrpc": "2.0",
            "id": 1,
            "method": "initialize",
            "params": {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "causalpharm-client", "version": "0.1.0"},
            },
        }
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        init_resp = await client.post(mcp_url, json=init_payload, headers=headers)
        init_resp.raise_for_status()
        session_id = init_resp.headers.get("mcp-session-id")
        if session_id:
            headers["mcp-session-id"] = session_id

        # 2. MCP JSON-RPC tools/call
        call_payload = {
            "jsonrpc": "2.0",
            "id": 2,
            "method": "tools/call",
            "params": {
                "name": tool_name,
                "arguments": arguments,
            },
        }
        resp = await client.post(mcp_url, json=call_payload, headers=headers)
        resp.raise_for_status()
        data = resp.json()
        if "error" in data:
            raise RuntimeError(f"MCP error calling {tool_name}: {data['error']}")
        result = data.get("result", {})
        if result.get("isError"):
            content = result.get("content", [])
            msg = content[0].get("text", "Unknown MCP tool error") if content else "Unknown MCP tool error"
            raise RuntimeError(msg)
        content = result.get("content", [])
        text = content[0].get("text", "{}") if content else "{}"
        return json.loads(text)


async def _list_remote_mcp_tools(mcp_url: str) -> List[Dict[str, Any]]:
    """Query tools/list over Streamable HTTP MCP JSON-RPC."""
    async with _build_local_httpx_client() as client:
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        init_resp = await client.post(
            mcp_url,
            json={
                "jsonrpc": "2.0",
                "id": 1,
                "method": "initialize",
                "params": {
                    "protocolVersion": "2025-03-26",
                    "capabilities": {},
                    "clientInfo": {"name": "causalpharm-health", "version": "0.1.0"},
                },
            },
            headers=headers,
        )
        init_resp.raise_for_status()
        session_id = init_resp.headers.get("mcp-session-id")
        if session_id:
            headers["mcp-session-id"] = session_id

        list_resp = await client.post(
            mcp_url,
            json={"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}},
            headers=headers,
        )
        list_resp.raise_for_status()
        data = list_resp.json()
        return data.get("result", {}).get("tools", [])


async def call_mcp_tool_async(
    tool_name: str,
    arguments: Dict[str, Any],
    mcp_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Call an MCP tool over Streamable HTTP (if available), falling back to in-process MCPServer."""
    url = mcp_url or DEFAULT_MCP_HTTP_URL
    if url:
        try:
            payload = await _call_remote_mcp_http(url, tool_name, arguments)
            return {"transport": "streamable-http", "endpoint": url, "result": payload}
        except Exception:
            pass

    # Fallback: genuine in-process MCPServer dispatch (validates schema through MCP SDK)
    raw = await local_mcp_server.call_tool(tool_name, arguments)
    if hasattr(raw, "content"):
        blocks = raw.content
    elif isinstance(raw, tuple):
        blocks = raw[0]
    else:
        blocks = raw
    text = blocks[0].text if blocks and hasattr(blocks[0], "text") else "{}"
    return {"transport": "in-process-mcp", "endpoint": "local://MCPServer", "result": json.loads(text)}


def call_mcp_tool_sync(
    tool_name: str,
    arguments: Dict[str, Any],
    mcp_url: Optional[str] = None,
) -> Dict[str, Any]:
    """Synchronous wrapper around `call_mcp_tool_async` safe for CLI & background thread calls."""
    return asyncio.run(call_mcp_tool_async(tool_name, arguments, mcp_url=mcp_url))


async def probe_mcp_status(mcp_url: Optional[str] = None) -> Dict[str, Any]:
    """Check live Streamable HTTP MCP server connectivity and list all registered tools."""
    url = mcp_url or DEFAULT_MCP_HTTP_URL
    t0 = time.perf_counter()
    try:
        tools = await _list_remote_mcp_tools(url)
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "status": "CONNECTED",
            "transport": "streamable-http",
            "endpoint": url,
            "latency_ms": latency_ms,
            "tool_count": len(tools),
            "tools": [
                {"name": t["name"], "description": (t.get("description") or "").strip()}
                for t in tools
            ],
        }
    except Exception as exc:
        local_tools = await local_mcp_server.list_tools()
        latency_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return {
            "status": "LOCAL_FALLBACK",
            "transport": "in-process-mcp",
            "endpoint": url,
            "error": str(exc),
            "latency_ms": latency_ms,
            "tool_count": len(local_tools),
            "tools": [
                {"name": t.name, "description": (t.description or "").strip()}
                for t in local_tools
            ],
        }
