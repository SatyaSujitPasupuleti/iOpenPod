"""Custom theme and desktop command contracts."""

from unittest.mock import Mock

import pytest

from iOpenPod.app.agent import dispatch
from iOpenPod.app.core.settings.definitions import AppearanceMode, DarkTheme
from iOpenPod.GUI.presentation.theme.tokens import load_palettes, tokens_for
from iPodDB.library import Track


def test_palette_overlay_is_atomic() -> None:
    original = tokens_for(DarkTheme.SLATE)
    try:
        load_palettes(b'{"slate":{"accent":"#112233"}}')
        assert tokens_for(DarkTheme.SLATE).accent == "#112233"
        assert tokens_for(DarkTheme.SLATE).window == original.window
        for data in (
            b'{"slate":{"text":"url(file)"}}',
            b'{"slate":{"typo":"#112233"}}',
            b'{"missing":{}}',
        ):
            with pytest.raises(ValueError):
                load_palettes(data)
            assert tokens_for(DarkTheme.SLATE).accent == "#112233"
    finally:
        load_palettes(b"{}")
    assert tokens_for(DarkTheme.SLATE) == original


def test_agent_commands() -> None:
    app = Mock()
    app.library_workspace.tracks = (Track(1, "Rain", "Blue", "Sky", 1000),)
    assert dispatch(app, "search", "BLUE") == [
        {"id": 1, "title": "Rain", "artist": "Blue", "album": "Sky"}
    ]
    dispatch(app, "theme", "slate")
    app.theme_manager.set_dark_theme.assert_called_once_with(DarkTheme.SLATE)
    app.theme_manager.set_mode.assert_called_once_with(AppearanceMode.DARK)
    dispatch(app, "playback", "pause")
    app.playback_controller.pause.assert_called_once_with()
    for command, value in (
        ("playback", "shutdown"),
        ("search", " "),
        ("shell", "ls"),
        ("theme", "invalid"),
    ):
        with pytest.raises(ValueError):
            dispatch(app, command, value)
