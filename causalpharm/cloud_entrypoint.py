"""Single-Container Cloud Entrypoint for CausalPharm-Sandbox.

Runs BOTH the Streamable HTTP MCP Tool Server (internal localhost) and the public
Web Workbench (bound to 0.0.0.0:$PORT) inside one container for seamless deployment
on Google Cloud Run, Render, Railway, Fly.io, or Hugging Face Spaces.
"""

from __future__ import annotations

import os
import subprocess
import sys
import time

import httpx


def main() -> None:
    web_port = int(os.environ.get("PORT", "8500"))
    # Avoid colliding with $PORT (Cloud Run defaults PORT=8080)
    mcp_port = 8081 if web_port == 8080 else 8080
    mcp_url = f"http://127.0.0.1:{mcp_port}/mcp"
    os.environ["CAUSALPHARM_MCP_URL"] = mcp_url

    mcp_proc = subprocess.Popen(
        [
            sys.executable,
            "-m",
            "causalpharm.cli",
            "mcp-server",
            "--transport",
            "streamable-http",
            "--host",
            "127.0.0.1",
            "--port",
            str(mcp_port),
        ]
    )

    # Wait briefly for MCP server to become ready
    for _ in range(30):
        try:
            r = httpx.post(
                mcp_url,
                headers={"Content-Type": "application/json", "Accept": "application/json, text/event-stream"},
                json={
                    "jsonrpc": "2.0",
                    "id": 1,
                    "method": "initialize",
                    "params": {
                        "protocolVersion": "2025-03-26",
                        "capabilities": {},
                        "clientInfo": {"name": "cloud-boot", "version": "0.1.0"},
                    },
                },
                timeout=2.0,
            )
            if r.status_code == 200:
                break
        except Exception:
            time.sleep(0.25)

    try:
        from causalpharm.web import run_web_server

        run_web_server(host="0.0.0.0", port=web_port)
    finally:
        mcp_proc.terminate()
        mcp_proc.wait(timeout=5)


if __name__ == "__main__":
    main()
