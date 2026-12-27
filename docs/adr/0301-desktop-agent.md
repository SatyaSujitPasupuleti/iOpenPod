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
