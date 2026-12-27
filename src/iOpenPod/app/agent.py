"""Opt-in local desktop commands, executed on the Qt event thread."""

import json
import logging
from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from iOpenPod.app.agent_library import library_command
from iOpenPod.app.core.settings.definitions import AppearanceMode, DarkTheme, LightTheme

if TYPE_CHECKING:
    from iOpenPod.app.context import AppContext

ENDPOINT = "iOpenPod-agent-v1"


def dispatch(app: "AppContext", command: str, value: str = "") -> object:
    theme = app.theme_manager
    player = app.playback_controller
    tracks = app.library_workspace.tracks
    if command == "themes":
        return {"light": list(LightTheme), "dark": list(DarkTheme)}
    if command == "theme":
        if value == "system":
            theme.set_mode(AppearanceMode.SYSTEM)
        elif value in LightTheme:
            theme.set_light_theme(LightTheme(value))
            theme.set_mode(AppearanceMode.LIGHT)
        else:
            theme.set_dark_theme(DarkTheme(value))
            theme.set_mode(AppearanceMode.DARK)
    elif command == "search":
        query = value.strip().casefold()
        if not query or len(query) > 200:
            raise ValueError("Enter 1 to 200 characters")
        matches = []
        for track in tracks:
            if any(
                query in field.casefold()
                for field in (track.title, track.artist, track.album)
            ):
                matches.append(
                    {
                        "id": track.track_id,
                        "title": track.title,
                        "artist": track.artist,
                        "album": track.album,
                    }
                )
                if len(matches) == 50:
                    break
        return matches
    elif command == "playback":
        action = {
            "play": player.play,
            "pause": player.pause,
            "previous": player.previous,
            "next": player.next,
        }.get(value)
        if action is None:
            raise ValueError("Unknown playback action")
        action()
    elif command != "status":
        raise ValueError("Unknown command")
    current = player.current_track
    return {
        "mode": theme.mode.value,
        "theme": theme.effective_theme.value,
        "tracks": len(tracks),
        "playing": player.playing,
        "title": current.title if current else None,
    }


class AgentServer(QLocalServer):
    def __init__(self, app: "AppContext", parent: QObject) -> None:
        super().__init__(parent)
        self.app = app
        self.setSocketOptions(QLocalServer.SocketOption.UserAccessOption)
        self.newConnection.connect(self.accept_request)
        if not self.listen(ENDPOINT):
            logging.getLogger(__name__).warning(
                "Agent disabled: %s", self.errorString()
            )

    def accept_request(self) -> None:
        socket = self.nextPendingConnection()
        if socket is None:
            return
        socket.setReadBufferSize(65536)
        socket.disconnected.connect(socket.deleteLater)
        timer = QTimer(socket)
        timer.setSingleShot(True)
        timer.timeout.connect(lambda: socket.abort())
        timer.start(5000)
        socket.readyRead.connect(lambda: self.respond(socket))
        self.respond(socket)

    def respond(self, socket: QLocalSocket) -> None:
        if not socket.canReadLine():
            return
        socket.readyRead.disconnect()
        try:
            request = json.loads(bytes(socket.readLine()))
            if (
                not isinstance(request, list)
                or len(request) != 2
                or not isinstance(request[0], str)
                or not isinstance(request[1], (str, dict))
            ):
                raise ValueError("Expected command and value")
            command, value = request
            result = (
                library_command(self.app.library_workspace, command, value)
                if isinstance(value, dict)
                else dispatch(self.app, command, value)
            )
            response = {"result": result}
        except ValueError as exc:
            response = {"error": str(exc)}
        except Exception:
            logging.getLogger(__name__).exception("Agent command failed")
            response = {"error": "Desktop command failed"}
        socket.write(json.dumps(response).encode() + b"\n")
        socket.disconnectFromServer()
