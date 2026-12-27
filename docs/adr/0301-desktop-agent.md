# ADR-0301 · Custom desktop palettes and local MCP control

## Customize a palette

Create `themes.json` beside `settings-v2.json`. On macOS use
`~/Library/Application Support/iOpenPod/themes.json`. On Windows use
`%APPDATA%\iOpenPod\themes.json`. Linux uses
`$XDG_CONFIG_HOME/iopenpod/themes.json` or `~/.config/iopenpod/themes.json`.

For example, save this file, restart the fork and choose Slate in Appearance.

```json
{
  "slate": {
    "window": "#101722",
    "surface": "#182334",
    "accent": "#6BE3CD",
    "accent_hover": "#8FEEDA",
    "accent_pressed": "#48C9B3",
    "accent_ink": "#09231E",
    "focus": "#6BE3CD"
  }
}
```

Keys are existing palette IDs. Each inherits its original
[ThemeTokens](../../src/iOpenPod/GUI/presentation/theme/tokens.py).
Use six-digit hex colors and check text contrast yourself. Unknown palettes,
unknown roles, malformed colors or files over 64 KiB cause the entire file to
be ignored. Delete the file and restart to restore defaults.

## Connect an agent

Close other copies of iOpenPod. From this checkout with uv installed, run
the following in a POSIX shell. The desktop shares the usual iOpenPod settings.

```sh
uv sync --locked
IOPENPOD_MCP=1 uv run main.py
```

On PowerShell use `$env:IOPENPOD_MCP = "1"` before `uv run main.py`.
Configure a stdio MCP client with an absolute checkout path and a visible uv
executable. For example, in Codex configuration use the following table.

```toml
[mcp_servers.iopenpod]
command = "uv"
args = ["run", "--directory", "/absolute/path/to/iOpenPod", "--with", "mcp>=1.12,<2", "python", "-m", "scripts.agent_mcp"]
```

Try asking the agent to list themes, switch to orchid, search for an artist,
or pause playback. The available tools are listed below.

| Tool | Behavior |
| --- | --- |
| `status()` | Active palette, mode, track count, playback and title |
| `list_themes()` | Light and dark palette IDs |
| `set_theme(name)` | Save a palette and mode or use `system` |
| `search_tracks(query)` | First 50 title, artist or album matches in the loaded Library |
| `playback(action)` | Desktop queue play, pause, next or previous |

## Decision and consequences

Keep the MCP SDK in a separate optional uv environment so desktop installs
avoid its dependencies. The first agent launch needs package access.
The adapter forwards named requests to a Qt local socket on the GUI thread.
Any local process with access as the same user can issue these commands while
enabled. Track metadata can reach the connected agent. There is no shell tool,
network listener, Sync or device editing command. Quit and relaunch without
the environment variable to disable access. Only one desktop instance can
serve commands at a time.

## Edit the loaded Library

The same configuration now exposes draft editing. Restart the desktop and
MCP client after upgrading. While enabled, other processes running as your
user can also change the draft. Review all pending changes in iOpenPod before
saving or syncing. The agent cannot commit a draft to the device.

Try “Create a Road Trip playlist with my highest-rated jazz tracks, skip
duplicates, then show me the track count.” Or “Change the genre of every
track on this album to Ambient and leave the rest of the metadata alone.”

| Tool | Behavior |
| --- | --- |
| `library_tracks` | Browse or search tracks with tags and ratings |
| `list_playlists` | Find playlist IDs and editable flags |
| `playlist_entries` | Inspect exact occurrences of tracks |
| `edit_tracks` | Apply shared tags or a 0–100 rating to up to 200 tracks |
| `create_playlist` | Start a regular playlist, optionally with tracks |
| `rename_playlist` | Rename a regular playlist |
| `append_tracks` | Add up to 200 tracks, preserving duplicates |
| `edit_playlist_entries` | Move up, move down or remove up to 100 occurrences |
| `remove_playlist` | Stage removal by ID and exact name, keeping tracks |
| `remove_library_tracks` | Stage deletion of up to 200 tracks and all their occurrences with explicit confirmation |

Use the three read tools above for IDs and a revision. Follow `next_offset`
until null. Playlist IDs are strings to preserve large integers. Pass the
revision to each edit and use the returned revision for the next one. If the
Library changes during paging, after a timeout or on a stale revision error,
read again and verify the selection before proceeding. Never blindly retry an
append. Multiple calls are separate draft edits. Earlier successful changes
remain if a later call fails. Library edits share the desktop save lock and
validation rules. No filesystem paths or arbitrary commands are accepted.
