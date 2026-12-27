"""Custom theme and desktop command contracts."""

from unittest.mock import Mock

import pytest

from iOpenPod.app.agent import dispatch
from iOpenPod.app.agent_library import library_command, revision
from iOpenPod.app.core.settings.definitions import AppearanceMode, DarkTheme
from iOpenPod.app.library_workspace import LibraryWorkspace
from iOpenPod.GUI.presentation.theme.tokens import load_palettes, tokens_for
from iPodDB.library import LibrarySnapshot, Playlist, PlaylistKind, Track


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


@pytest.fixture
def library() -> LibraryWorkspace:
    w = LibraryWorkspace()
    w.load(
        LibrarySnapshot(
            tracks=tuple(Track(i, "Rain", "Blue", "Sky", 1000) for i in range(1, 53)),
            playlists=(Playlist(99, "Folder", PlaylistKind.FOLDER),),
        )
    )
    return w


def test_library_edits(library: LibraryWorkspace) -> None:
    w = library
    read = library_command(w, "tracks", {"query": "blue"})
    assert read["next_offset"] == 50
    assert library_command(w, "tracks", {"offset": 50})["next_offset"] is None
    fields = {
        "title": "Day",
        "album": "New",
        "artist": "Me",
        "album_artist": "Us",
        "year": 2020,
        "track_number": 3,
        "genre": "Jazz",
        "rating": 80,
    }
    args = {"revision": read["revision"], "track_ids": [1, 2], "fields": fields}
    result = library_command(w, "edit_tracks", args)
    assert result["changed"] and w.tracks[1].rating == 80 and w.tracks[0].title == "Day"
    with pytest.raises(ValueError, match="changed"):
        library_command(w, "edit_tracks", args)
    with pytest.raises(ValueError):
        library_command(
            w,
            "edit_tracks",
            {
                "revision": revision(w),
                "track_ids": [1, 999],
                "fields": {"title": "Bad"},
            },
        )
    assert w.tracks[0].title == "Day"
    w.set_locked(True)
    with pytest.raises(ValueError, match="save"):
        library_command(w, "create_playlist", {"name": "Busy", "revision": revision(w)})


def test_playlist_occurrences(library: LibraryWorkspace) -> None:
    w = library

    def run(cmd: str, **kw: object) -> dict[str, object]:
        return library_command(w, cmd, {"revision": revision(w), **kw})

    pid = str(run("create_playlist", name="Mix", track_ids=[1, 2])["playlist_id"])
    run("rename_playlist", playlist_id=pid, name="Road")
    run("append_tracks", playlist_id=pid, track_ids=[1])
    assert run("playlists")["dirty"]
    p = w.playlist(int(pid))
    assert p and p.name == "Road"
    assert run("entries", playlist_id=pid)["items"]
    run(
        "edit_entries",
        playlist_id=pid,
        entry_ids=[p.entries[2].entry_id],
        action="remove",
    )
    assert [t.track_id for t in w.tracks_for(int(pid))] == [1, 2]
    with pytest.raises(ValueError):
        run("remove_tracks", track_ids=[1])
    assert w.track(1)
    run("remove_tracks", track_ids=[1], confirm=True)
    assert w.track(1) is None and len(w.tracks_for(int(pid))) == 1
    with pytest.raises(ValueError):
        run("remove_playlist", playlist_id="99", confirm_name="Folder")
    with pytest.raises(ValueError):
        run("remove_playlist", playlist_id=pid, confirm_name="Mix")
    run("remove_playlist", playlist_id=pid, confirm_name="Road")
    assert w.playlist(int(pid)) is None and w.track(2)
    w.reset_changes()
    assert w.track(1) and not w.dirty
