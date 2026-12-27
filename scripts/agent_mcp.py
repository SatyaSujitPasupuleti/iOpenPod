"""Run with uv run --with 'mcp>=1.12,<2' python -m scripts.agent_mcp."""

import json
from typing import Literal

from mcp.server.fastmcp import FastMCP
from PySide6.QtNetwork import QLocalSocket

from iOpenPod.app.agent import ENDPOINT

server = FastMCP("iOpenPod")


def call(command: str, value: str = "") -> str:
    socket = QLocalSocket()
    socket.connectToServer(ENDPOINT)
    if not socket.waitForConnected(2000):
        raise RuntimeError("Start iOpenPod with IOPENPOD_MCP=1")
    try:
        socket.write(json.dumps([command, value]).encode() + b"\n")
        socket.flush()
        while not socket.canReadLine():
            if socket.bytesAvailable() > 4_000_000 or not socket.waitForReadyRead(5000):
                raise RuntimeError("No complete reply from iOpenPod")
        reply = json.loads(bytes(socket.readLine()))
        if "error" in reply:
            raise ValueError(reply["error"])
        return json.dumps(reply["result"], ensure_ascii=False)
    finally:
        socket.abort()


@server.tool()
def status() -> str:
    """Show current theme, library size and playback state."""
    return call("status")


@server.tool()
def list_themes() -> str:
    """List installed light and dark palettes."""
    return call("themes")


@server.tool()
def set_theme(name: str) -> str:
    """Persist an exact palette name or follow the OS with system."""
    return call("theme", name)


@server.tool()
def search_tracks(query: str) -> str:
    """Find up to 50 tracks by title, artist or album in the loaded library."""
    return call("search", query)


@server.tool()
def playback(action: Literal["play", "pause", "previous", "next"]) -> str:
    """Control the desktop playback queue."""
    return call("playback", action)


if __name__ == "__main__":
    server.run(transport="stdio")
