"""Revision-checked operations on the same Library draft as the desktop."""

from uuid import uuid4

from iOpenPod.app.library_workspace import LibraryWorkspace, TrackUpdate
from iPodDB.library import PlaylistKind, TrackFieldEdit

_SESSION = uuid4().hex


def revision(workspace: LibraryWorkspace) -> str:
    current = workspace.edit_revision
    return f"{_SESSION}-{current.generation}-{current.revision}"


def _ids(value: object, *, empty: bool = False) -> tuple[int, ...]:
    if (
        not isinstance(value, list)
        or len(value) > 200
        or (not value and not empty)
        or any(type(i) is not int for i in value)
    ):
        raise ValueError("Supply up to 200 integer Track IDs")
    return tuple(value)


def _text(value: object) -> str:
    if not isinstance(value, str) or len(value) > 500 or "\0" in value:
        raise ValueError("Expected text up to 500 characters")
    value.encode("utf-8")
    return value


def _fields(value: object) -> tuple[TrackFieldEdit, ...]:
    if not isinstance(value, dict) or not value:
        raise ValueError("Choose metadata fields to edit")
    edits = []
    for key, item in value.items():
        if key in ("title", "artist", "album", "genre", "album_artist"):
            edits.append(TrackFieldEdit(key, _text(item)))
        elif key in ("year", "track_number", "rating") and type(item) is int:
            if key == "rating" and not 0 <= item <= 100:
                raise ValueError("Rating must be 0 to 100")
            edits.append(TrackFieldEdit(key, item))
        else:
            raise ValueError(f"Unsupported field or value: {key}")
    return tuple(edits)


def library_command(
    w: LibraryWorkspace, command: str, args: dict[str, object]
) -> dict[str, object]:
    if w.snapshot is None:
        raise ValueError("Load an iPod Library first")
    token = revision(w)
    if command in ("tracks", "playlists", "entries"):
        offset = args.get("offset", 0)
        if type(offset) is not int or offset < 0:
            raise ValueError("Offset must be nonnegative")
        result: dict[str, object] = {
            "revision": token,
            "dirty": w.dirty,
            "locked": w.locked,
        }
        if command == "tracks":
            query = _text(args.get("query", "")).strip().casefold()
            rows = []
            skipped = 0
            for t in w.tracks:
                if query and not any(
                    query in s.casefold()
                    for s in (t.title, t.artist, t.album, t.genre, t.album_artist)
                ):
                    continue
                if skipped < offset:
                    skipped += 1
                    continue
                rows.append(
                    {
                        "id": t.track_id,
                        "title": t.title,
                        "artist": t.artist,
                        "album": t.album,
                        "genre": t.genre,
                        "album_artist": t.album_artist,
                        "year": t.year,
                        "rating": t.rating,
                        "track_number": t.track_number,
                    }
                )
                if len(rows) == 51:
                    break
        elif command == "playlists":
            rows = [
                {
                    "id": str(p.playlist_id),
                    "name": p.name,
                    "kind": p.kind.value,
                    "count": len(p.entries),
                    "editable": p.kind == PlaylistKind.PLAYLIST
                    and not p.system_managed,
                }
                for p in w.playlists[offset : offset + 51]
            ]
        else:
            playlist = w.playlist(int(_text(args.get("playlist_id"))))
            if playlist is None:
                raise ValueError("Unknown Playlist")
            rows = [
                {
                    "entry_id": e.entry_id,
                    "track_id": e.track_id,
                    "title": track.title if (track := w.track(e.track_id)) else None,
                }
                for e in playlist.entries[offset : offset + 51]
            ]
        result.update(
            items=rows[:50], next_offset=offset + 50 if len(rows) > 50 else None
        )
        return result

    if args.get("revision") != token:
        raise ValueError(
            "Library changed. Read the current Library and recheck IDs before editing."
        )
    expected = w.edit_revision
    w.require_revision(expected)
    details: dict[str, object] = {}
    if command == "edit_tracks":
        ids = _ids(args.get("track_ids"))
        fields = _fields(args.get("fields"))
        w.apply_track_edits(tuple(TrackUpdate(i, fields) for i in ids), expected)
        details["track_ids"] = ids
    elif command == "remove_tracks":
        ids = _ids(args.get("track_ids"))
        if args.get("confirm") is not True:
            raise ValueError("Confirm Library removal explicitly")
        w.remove_tracks(ids, expected)
        details["removed_track_ids"] = ids
    elif command == "create_playlist":
        created = w.create(
            PlaylistKind.PLAYLIST,
            _text(args.get("name")),
            track_ids=_ids(args.get("track_ids", []), empty=True),
        )
        details["playlist_id"] = str(created.playlist_id)
    elif command in (
        "rename_playlist",
        "append_tracks",
        "edit_entries",
        "remove_playlist",
    ):
        pid = int(_text(args.get("playlist_id")))
        p = w.playlist(pid)
        if p is None or p.kind != PlaylistKind.PLAYLIST or p.system_managed:
            raise ValueError("Choose an editable regular Playlist")
        if command == "rename_playlist":
            w.rename(pid, _text(args.get("name")))
        elif command == "append_tracks":
            w.set_tracks(
                pid, tuple(e.track_id for e in p.entries) + _ids(args.get("track_ids"))
            )
        elif command == "edit_entries":
            entries = args.get("entry_ids")
            action = args.get("action")
            if (
                not isinstance(entries, list)
                or not 1 <= len(entries) <= 100
                or not isinstance(action, str)
                or action not in ("up", "down", "remove")
            ):
                raise ValueError("Choose 1-100 entries and up, down or remove")
            w.edit_entries(pid, tuple(_text(e) for e in entries), action, expected)
        else:
            if args.get("confirm_name") != p.name:
                raise ValueError("Confirm the exact Playlist name")
            w.remove_playlist(pid, expected)
        details["playlist_id"] = str(pid)
    else:
        raise ValueError("Unknown Library command")
    return {
        **details,
        "revision": revision(w),
        "changed": revision(w) != token,
        "dirty": w.dirty,
        "device_written": False,
    }
