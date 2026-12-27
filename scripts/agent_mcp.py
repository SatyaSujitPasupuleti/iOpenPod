"""Run with uv run --with 'mcp>=1.12,<2' python -m scripts.agent_mcp."""

import json
import sys
from pathlib import Path
from typing import Literal

from mcp.server.fastmcp import FastMCP
from PySide6.QtNetwork import QLocalSocket

# Match main.py when an older editable install is present.
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from iOpenPod.app.agent import ENDPOINT

server = FastMCP("iOpenPod")


def call(command: str, value: str | dict[str, object] = "") -> str:
    socket = QLocalSocket()
    socket.connectToServer(ENDPOINT)
    if not socket.waitForConnected(2000):
        raise RuntimeError("Start iOpenPod with IOPENPOD_MCP=1")
    try:
        data = json.dumps([command, value]).encode() + b"\n"
        if len(data) > 65536:
            raise ValueError("Request too large. Split into smaller edits.")
        socket.write(data)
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


@server.tool()
def library_tracks(query: str = "", offset: int = 0) -> str:
    """Browse or search title, artist, album or genre. Returns 50 rows, next_offset and revision for edits."""
    return call("tracks", {"query": query, "offset": offset})


@server.tool()
def list_playlists(offset: int = 0) -> str:
    """List playlists and editable flags with the current Library revision."""
    return call("playlists", {"offset": offset})


@server.tool()
def playlist_entries(playlist_id: str, offset: int = 0) -> str:
    """Read ordered occurrences, including distinct entry IDs for duplicates, and revision."""
    return call("entries", {"playlist_id": playlist_id, "offset": offset})


@server.tool()
def edit_tracks(
    revision: str,
    track_ids: list[int],
    title: str | None = None,
    artist: str | None = None,
    album: str | None = None,
    album_artist: str | None = None,
    genre: str | None = None,
    year: int | None = None,
    track_number: int | None = None,
    rating: int | None = None,
) -> str:
    """Stage shared metadata on 1-200 tracks from library_tracks. Rating 0-100. Omitted fields stay unchanged. Review in desktop before Sync."""
    fields = {
        "title": title,
        "artist": artist,
        "album": album,
        "album_artist": album_artist,
        "genre": genre,
        "year": year,
        "track_number": track_number,
        "rating": rating,
    }
    return call(
        "edit_tracks",
        {
            "revision": revision,
            "track_ids": track_ids,
            "fields": {k: v for k, v in fields.items() if v is not None},
        },
    )


@server.tool()
def create_playlist(
    revision: str, name: str, track_ids: list[int] | None = None
) -> str:
    """Stage a regular playlist with up to 200 ordered tracks. Returns playlist_id and new revision."""
    return call(
        "create_playlist",
        {"revision": revision, "name": name, "track_ids": track_ids or []},
    )


@server.tool()
def rename_playlist(revision: str, playlist_id: str, name: str) -> str:
    """Stage a regular playlist rename using the latest revision."""
    return call(
        "rename_playlist",
        {"revision": revision, "playlist_id": playlist_id, "name": name},
    )


@server.tool()
def append_tracks(revision: str, playlist_id: str, track_ids: list[int]) -> str:
    """Stage 1-200 additions to a regular playlist. Duplicates are allowed. Existing sort rules apply."""
    return call(
        "append_tracks",
        {"revision": revision, "playlist_id": playlist_id, "track_ids": track_ids},
    )


@server.tool()
def edit_playlist_entries(
    revision: str,
    playlist_id: str,
    entry_ids: list[str],
    action: Literal["remove", "up", "down"],
) -> str:
    """Stage removal or one-step movement of up to 100 occurrences from playlist_entries. Keeps Library tracks."""
    return call(
        "edit_entries",
        {
            "revision": revision,
            "playlist_id": playlist_id,
            "entry_ids": entry_ids,
            "action": action,
        },
    )


@server.tool()
def remove_playlist(revision: str, playlist_id: str, confirm_name: str) -> str:
    """Stage removal of one regular playlist only. Supply exact name after checking user intent. Keeps tracks."""
    return call(
        "remove_playlist",
        {
            "revision": revision,
            "playlist_id": playlist_id,
            "confirm_name": confirm_name,
        },
    )


@server.tool()
def remove_library_tracks(
    revision: str, track_ids: list[int], confirm: bool = False
) -> str:
    """Stage deletion from Library AND all playlists. Only confirm for explicit Library deletion requests. Review before Sync."""
    return call(
        "remove_tracks",
        {"revision": revision, "track_ids": track_ids, "confirm": confirm},
    )


if __name__ == "__main__":
    server.run(transport="stdio")
