import asyncio
import json
import re
import sqlite3
import time

import aiohttp

from shared import config, logging as jb_logging
from shared.bus import Bus
from shared.sources import registry

SERVICE_NAME = "jb-library"
DB_PATH = "/var/lib/juk3-box/library.db"

# Free, keyless API -- be polite about request rate. Enrichment is a one-time
# background cost per track (cached forever after), so slow-and-steady is fine.
# Apple's iTunes Search API allows "approximately 20 calls per minute": one
# every 3 s. (It was 1.5 s, and Apple answers too many calls with 403/429.)
ENRICH_DELAY_S = 3.0
# After a failed lookup (no internet yet at boot, or Apple saying slow
# down): wait, longer each time it fails again in a row.
ENRICH_RETRY_DELAY_S = 30
ENRICH_RETRY_MAX_S = 600
ENRICH_PUBLISH_INTERVAL_S = 60
# Last.fm asks API clients to stay under 5 requests/second.
LASTFM_DELAY_S = 0.25
# A track counts as "played" once it has actually played this long (the
# same rule Last.fm scrobbling uses) -- so skips, and the moment iOS starts
# its own auto-advance pick before jb-core overrides it, don't count.
PLAY_COUNT_THRESHOLD_MS = 30_000

# Columns added after the table was first created -- applied in place so an
# existing library.db keeps its data.
MIGRATIONS = {
    "lastfm_listeners": "INTEGER",            # global popularity: distinct Last.fm listeners
    "popularity_checked": "INTEGER DEFAULT 0",
    # When a song first showed up in a sync after this phone's first one
    # (the UI's "New"). NULL for songs that were there from the start.
    "added_at": "REAL",
    # Thumbs up / thumbs down from the Now Playing overlay (one or the
    # other). Thumbs up was "favorite" before 0.4.14 and keeps the name.
    # A thumbs-down song stays out of shuffle and albums (jb-core).
    "favorite": "INTEGER DEFAULT 0",
    "disliked": "INTEGER DEFAULT 0",
    # The phone's own artist/album/genre, from jb-crawl's deep crawl (which
    # folder a title sits in). Shown in preference to the iTunes guesses in
    # artist/album/genre above, which stay as the fallback.
    "phone_artist": "TEXT",
    "phone_album": "TEXT",
    "phone_genre": "TEXT",
    "album_track": "INTEGER",   # 1-based position in phone_album
    # A USB drive song: when the jukebox first found it (the Drives page's New).
    "first_seen": "REAL",
    # When the iTunes lookup last answered for this song (NULL: never). An
    # app song with its own cover still needs one for its genre (below).
    "looked_up": "REAL",
}

# Deep-crawl tables (jb-crawl). Stored by title, never by play path: play
# paths die on every reconnect, titles don't.
DEEP_SCHEMA = """
    CREATE TABLE IF NOT EXISTS playlists (
        phone_mac TEXT NOT NULL,
        name TEXT NOT NULL,
        position INTEGER NOT NULL,
        title TEXT NOT NULL,
        PRIMARY KEY (phone_mac, name, position)
    );
    -- The phone's Albums > Recently Added order (0 = newest): the true
    -- order for the UI's New row.
    CREATE TABLE IF NOT EXISTS album_recent (
        phone_mac TEXT NOT NULL,
        album TEXT NOT NULL,
        rank INTEGER NOT NULL,
        PRIMARY KEY (phone_mac, album)
    );
    -- Every album on the phone (names only, the phone's order): what the
    -- board's Albums view lists. Contents come later, on demand. Keyed by
    -- position: names repeat (7 pairs on the user's phone, e.g. two
    -- "Greatest Hits"), and read_albums tells them apart.
    CREATE TABLE IF NOT EXISTS album_index (
        phone_mac TEXT NOT NULL,
        position INTEGER NOT NULL,
        name TEXT NOT NULL,
        PRIMARY KEY (phone_mac, position)
    );
    -- An album's songs, fetched when someone first opens it, under its key
    -- (read_albums: the name, or "Name (2)" for a repeated one). uid is the
    -- phone's ID for the song, the same as in Songs, so it matches the
    -- end of the library's play path exactly (unlike titles, which repeat).
    CREATE TABLE IF NOT EXISTS album_tracks (
        phone_mac TEXT NOT NULL,
        album TEXT NOT NULL,
        position INTEGER NOT NULL,
        title TEXT NOT NULL,
        uid TEXT NOT NULL,
        PRIMARY KEY (phone_mac, album, position)
    );
    -- USB drives: the owner's edits to a drive song's info (the drive is
    -- read-only, so they live here, on top of the file's tags; NULL = the tag),
    -- and each drive seen, for the Drives page's history.
    CREATE TABLE IF NOT EXISTS drive_edits (
        drive TEXT NOT NULL,
        path TEXT NOT NULL,
        title TEXT, artist TEXT, album TEXT, genre TEXT, album_track INTEGER,
        updated_at REAL,
        PRIMARY KEY (drive, path)
    );
    CREATE TABLE IF NOT EXISTS drive_info (
        drive TEXT PRIMARY KEY,
        label TEXT,
        last_seen REAL
    );
    -- Apple Music songs played here (docs/contracts/apple-music.md): not the
    -- owner's library, so never in tracks (the song list, New, Shuffle), but
    -- they count in Recents and Most Played. Keyed by Apple's song id: the
    -- same song from either phone is one song. The rest is the Track the
    -- screen picked, as jb-source-helper's now-playing carries it.
    CREATE TABLE IF NOT EXISTS catalog_plays (
        song_id TEXT PRIMARY KEY,
        title TEXT NOT NULL,
        artist TEXT, album TEXT, genre TEXT, artwork_url TEXT,
        item_path TEXT,
        duration_ms INTEGER,
        play_count INTEGER DEFAULT 0,
        last_played_at REAL
    );
"""

# Apple Music songs published for Recents and Most Played: the most recent.
CATALOG_PLAYS_SHOWN = 200


# A sync smaller than this fraction of the stored library is treated as a
# glitch (e.g. Bluetooth dropping mid-crawl) and doesn't remove anything.
PRUNE_MIN_FRACTION = 0.5
# A drive plugged in for the first time puts only this many of its newest
# songs in the screen's New row (later additions to it all count).
NEW_FROM_A_NEW_DRIVE = 20

TRACKS_SCHEMA = """
    CREATE TABLE IF NOT EXISTS {name} (
        phone_mac TEXT NOT NULL,
        title TEXT NOT NULL,
        -- Which copy of this title, in the phone's library order (0 = first).
        -- AVRCP browsing gives titles only and no stable per-track ID, so two
        -- different songs can share a title (22 such pairs were seen on the
        -- user's phone); (title, dup) keeps them both.
        dup INTEGER NOT NULL DEFAULT 0,
        item_path TEXT,
        artist TEXT,
        album TEXT,
        genre TEXT,
        artwork_url TEXT,
        enriched INTEGER DEFAULT 0,
        play_count INTEGER DEFAULT 0,
        last_played_at REAL,
        lastfm_listeners INTEGER,
        popularity_checked INTEGER DEFAULT 0,
        added_at REAL,
        favorite INTEGER DEFAULT 0,
        disliked INTEGER DEFAULT 0,
        PRIMARY KEY (phone_mac, title, dup)
    )
"""


# Sources that send their whole library with exact tags ("library": "whole"
# in their module.json, shared/sources.py), such as the 440's records: their
# songs are stored under phone_mac "source:<id>" and always shown, as a
# plugged-in drive's are.
WHOLE_LIBRARIES = registry().topics("library", library="whole")
WHOLE_NOW_PLAYING = registry().topics("now-playing", library="whole")


def get_db() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.execute(TRACKS_SCHEMA.format(name="tracks"))
    existing = {row[1] for row in conn.execute("PRAGMA table_info(tracks)")}
    for column, decl in MIGRATIONS.items():
        if column not in existing:
            conn.execute(f"ALTER TABLE tracks ADD COLUMN {column} {decl}")
    if "dup" not in existing:
        # Old schema keyed on (phone_mac, title): rebuild with the dup column
        # in the key (SQLite can't change a primary key in place). Existing
        # rows keep their enrichment and play counts as dup 0.
        conn.execute(TRACKS_SCHEMA.format(name="tracks_v2"))
        conn.execute(
            """
            INSERT INTO tracks_v2 (phone_mac, title, dup, item_path, artist, album, genre,
                artwork_url, enriched, play_count, last_played_at, lastfm_listeners, popularity_checked)
            SELECT phone_mac, title, 0, item_path, artist, album, genre, artwork_url, enriched,
                play_count, last_played_at, lastfm_listeners, popularity_checked FROM tracks
            """
        )
        conn.execute("DROP TABLE tracks")
        conn.execute("ALTER TABLE tracks_v2 RENAME TO tracks")
    # album_index used to be keyed by name, which merged albums sharing one;
    # rebuild it (it's refilled by jb-crawl's daily album list).
    pk = {r[1]: r[5] for r in conn.execute("PRAGMA table_info(album_index)")}
    if pk.get("name"):
        conn.execute("DROP TABLE album_index")
    conn.executescript(DEEP_SCHEMA)
    conn.commit()
    return conn


def _assign_by_title(conn, mac: str, title_to_values: dict, column: str) -> int:
    """Set `column` on each copy of each title. A title can sit under several
    values (two different songs sharing a name, by different artists): the
    Nth copy gets the Nth value, the best that title-only data allows.
    Returns rows changed."""
    changed = 0
    for title, values in title_to_values.items():
        dups = [r[0] for r in conn.execute(
            "SELECT dup FROM tracks WHERE phone_mac=? AND title=? ORDER BY dup", (mac, title))]
        for i, dup in enumerate(dups):
            value = values[min(i, len(values) - 1)]
            changed += conn.execute(
                f"UPDATE tracks SET {column}=? WHERE phone_mac=? AND title=? AND dup=?"
                f" AND {column} IS NOT ?", (value, mac, title, dup, value)).rowcount
    return changed


def store_deep(conn: sqlite3.Connection, mac: str, branch: str, data: dict) -> int:
    """Stores one branch of jb-crawl's deep crawl for a phone, replacing what
    that branch stored before. Returns how many rows changed. Raises
    ValueError on data it can't use (jb-crawl then crawls that branch again)."""
    changed = 0
    if branch == "playlists":
        playlists = data["playlists"]
        conn.execute("DELETE FROM playlists WHERE phone_mac=?", (mac,))
        conn.executemany(
            "INSERT INTO playlists (phone_mac, name, position, title) VALUES (?, ?, ?, ?)",
            [(mac, name, i, title) for name, titles in playlists.items() for i, title in enumerate(titles)])
        changed = len(playlists)
    elif branch == "artists":
        by_title = {}
        for artist, titles in data["artists"].items():
            for t in titles:
                by_title.setdefault(t, []).append(artist)
        before = dict(((r[0], r[1]), r[2]) for r in conn.execute(
            "SELECT title, dup, phone_artist FROM tracks WHERE phone_mac=?", (mac,)))
        changed = _assign_by_title(conn, mac, by_title, "phone_artist")
        # A song whose real artist is now known (or changed) gets its cover
        # and popularity looked up again, by artist + title this time.
        for title, dup, artist in conn.execute(
                "SELECT title, dup, phone_artist FROM tracks WHERE phone_mac=?", (mac,)).fetchall():
            if artist and before.get((title, dup)) != artist:
                conn.execute("UPDATE tracks SET enriched=0, popularity_checked=0"
                             " WHERE phone_mac=? AND title=? AND dup=?", (mac, title, dup))
    elif branch == "albums":
        by_title, track_no = {}, {}
        for album, titles in data["albums"].items():
            for i, t in enumerate(titles, 1):
                by_title.setdefault(t, []).append(album)
                track_no.setdefault(t, []).append(i)
        changed = _assign_by_title(conn, mac, by_title, "phone_album")
        changed += _assign_by_title(conn, mac, track_no, "album_track")
        conn.execute("DELETE FROM album_recent WHERE phone_mac=?", (mac,))
        conn.executemany("INSERT OR IGNORE INTO album_recent (phone_mac, album, rank) VALUES (?, ?, ?)",
                         [(mac, album, i) for i, album in enumerate(data.get("recent", []))])
    elif branch == "album_index":
        names = data["albums"]
        conn.execute("DELETE FROM album_index WHERE phone_mac=?", (mac,))
        conn.executemany("INSERT INTO album_index (phone_mac, position, name) VALUES (?, ?, ?)",
                         [(mac, i, n) for i, n in enumerate(names)])
        conn.execute("DELETE FROM album_recent WHERE phone_mac=?", (mac,))
        conn.executemany("INSERT OR IGNORE INTO album_recent (phone_mac, album, rank) VALUES (?, ?, ?)",
                         [(mac, a, i) for i, a in enumerate(data.get("recent", []))])
        changed = len(names)
    elif branch == "album":
        name, tracks = data["name"], data["tracks"]
        conn.execute("DELETE FROM album_tracks WHERE phone_mac=? AND album=?", (mac, name))
        conn.executemany(
            "INSERT INTO album_tracks (phone_mac, album, position, title, uid) VALUES (?, ?, ?, ?, ?)",
            [(mac, name, i, t["title"], str(t["uid"])) for i, t in enumerate(tracks)])
        # The songs themselves now know their real album and track number.
        for i, t in enumerate(tracks, 1):
            changed += conn.execute(
                "UPDATE tracks SET phone_album=?, album_track=? WHERE phone_mac=? AND item_path LIKE ?",
                (name, i, mac, f"%/item{t['uid']}")).rowcount
    elif branch == "genres":
        genre_of = {}
        for genre, artists in data["genres"].items():
            for a in artists:
                genre_of.setdefault(a.casefold(), genre)   # an artist's first genre
        for title, dup, artist in conn.execute(
                "SELECT title, dup, COALESCE(phone_artist, artist) FROM tracks WHERE phone_mac=?", (mac,)).fetchall():
            genre = genre_of.get((artist or "").casefold())
            if genre:
                changed += conn.execute(
                    "UPDATE tracks SET phone_genre=? WHERE phone_mac=? AND title=? AND dup=? AND phone_genre IS NOT ?",
                    (genre, mac, title, dup, genre)).rowcount
    else:
        raise ValueError(f"unknown branch {branch!r}")
    conn.commit()
    return changed


def album_key(title: str, nth: int) -> str:
    """An album's key: its name, or "Name (2)" for the second album with
    that name (nth counts from 0), so albums sharing a name stay apart."""
    return title if nth == 0 else f"{title} ({nth + 1})"


def read_albums(conn: sqlite3.Connection, mac: str | None = None) -> dict:
    """{albums: [{name (the key), title, nth, rank}] in the phone's order,
    contents: {key: [{title, uid}] in album order}} -- contents only for
    albums opened so far. nth = which album of that title it is (0 = first),
    what jb-crawl needs to open the right one."""
    albums, seen = [], {}
    for title, rank in conn.execute(
            "SELECT i.name, r.rank FROM album_index i LEFT JOIN album_recent r"
            " ON r.phone_mac = i.phone_mac AND r.album = i.name"
            " WHERE ? IS NULL OR i.phone_mac = ? ORDER BY i.phone_mac, i.position", (mac, mac)):
        nth = seen.get(title, 0)
        seen[title] = nth + 1
        albums.append({"name": album_key(title, nth), "title": title, "nth": nth, "rank": rank})
    contents = {}
    for album, title, uid in conn.execute(
            "SELECT album, title, uid FROM album_tracks WHERE ? IS NULL OR phone_mac = ?"
            " ORDER BY phone_mac, album, position", (mac, mac)):
        contents.setdefault(album, []).append({"title": title, "uid": uid})
    return {"albums": albums, "contents": contents}



def add_drive_albums(conn: sqlite3.Connection, albums: dict, drives: list[str]) -> dict:
    """read_albums' result with the albums on the drives plugged in.

    A drive's tags already give each album's songs in order, so its albums
    come with their contents (each song by item_path); nothing to fetch. An
    album the phone has too is listed once: its drive songs are known at
    once and play from the drive; the phone fills in the rest when it's
    opened ("partial" lists those still to fetch). Songs with no album tag
    stay out of Albums. Drive-only albums go in alphabetically among the
    phone's."""
    if not drives:
        return albums
    rows = conn.execute(
        """
        SELECT phone_album, title, item_path, album_track FROM tracks
        WHERE phone_mac IN (SELECT value FROM json_each(?)) AND phone_album IS NOT NULL
        ORDER BY phone_album COLLATE NOCASE, COALESCE(album_track, 1e9), title COLLATE NOCASE
        """, (json.dumps(drives),)).fetchall()
    found: dict[str, dict] = {}
    for album, title, item_path, _ in rows:
        a = found.setdefault(album.casefold(), {"title": album, "songs": []})
        a["songs"].append({"title": title, "item_path": item_path})
    if not found:
        return albums
    listed = list(albums.get("albums", []))
    contents = dict(albums.get("contents", {}))
    partial = list(albums.get("partial", []))
    by_title = {a["title"].casefold(): a for a in listed if a.get("nth", 0) == 0}
    for fold, drive_album in found.items():
        phone_album = by_title.get(fold)
        if phone_album:
            key = phone_album["name"]
            phone_songs = contents.get(key)
            if phone_songs is None:
                contents[key] = drive_album["songs"]
                partial.append(key)
                continue
            # The phone's list, with each song the drive has playing from the drive.
            on_drive = {s["title"].casefold(): s for s in drive_album["songs"]}
            merged, used = [], set()
            for s in phone_songs:
                d = on_drive.get(str(s.get("title", "")).casefold())
                merged.append({**s, "item_path": d["item_path"]} if d else s)
                if d:
                    used.add(d["item_path"])
            merged += [s for s in drive_album["songs"] if s["item_path"] not in used]
            contents[key] = merged
        else:
            key = drive_album["title"]
            entry = {"name": key, "title": key, "nth": 0, "rank": None, "drive": True}
            at = next((i for i, a in enumerate(listed) if a["title"].casefold() > fold), len(listed))
            listed.insert(at, entry)
            contents[key] = drive_album["songs"]
    return {**albums, "albums": listed, "contents": contents, "partial": partial}


def read_drives(conn: sqlite3.Connection, attached: list[str]) -> dict:
    """Every drive the jukebox has seen, newest first, for the admin's
    Drives page: the ones plugged in with their songs (as shown, edits
    included), the others as history."""
    edited = {(d, p) for d, p in conn.execute("SELECT drive, path FROM drive_edits")}
    out = []
    for drive, label, last_seen in conn.execute("SELECT drive, label, last_seen FROM drive_info ORDER BY last_seen DESC"):
        key = f"drive:{drive}"
        count, plays = conn.execute("SELECT COUNT(*), COALESCE(SUM(play_count), 0) FROM tracks WHERE phone_mac = ?",
                                    (key,)).fetchone()
        d = {"id": drive, "label": label, "last_seen": last_seen, "attached": key in attached,
             "song_count": count, "plays": plays}
        if d["attached"]:
            prefix = len(key) + 1
            d["songs"] = [
                {"item_path": r[0], "path": r[0][prefix:], "title": r[1], "artist": r[2], "album": r[3],
                 "genre": r[4], "album_track": r[5], "cover": r[6], "play_count": r[7] or 0, "first_seen": r[8],
                 "edited": (drive, r[0][prefix:]) in edited}
                for r in conn.execute(
                    "SELECT item_path, title, phone_artist, phone_album, phone_genre, album_track, artwork_url,"
                    " play_count, first_seen FROM tracks WHERE phone_mac = ? ORDER BY title COLLATE NOCASE", (key,))
            ]
        out.append(d)
    return {"drives": out}

def read_playlists(conn: sqlite3.Connection, mac: str | None = None) -> list:
    """[{name, titles}] for one phone (or every phone), in the phone's playlist order."""
    out = {}
    for name, title in conn.execute(
            "SELECT name, title FROM playlists WHERE ? IS NULL OR phone_mac = ? ORDER BY phone_mac, rowid",
            (mac, mac)):
        out.setdefault(name, []).append(title)
    return [{"name": n, "titles": t} for n, t in out.items()]


def forget_phone(conn: sqlite3.Connection, mac: str) -> int:
    """Removes everything stored about one phone (it was forgotten): its
    songs, playlists and albums, with their counts and favorites."""
    removed = 0
    for (table,) in conn.execute("SELECT name FROM sqlite_master WHERE type = 'table'").fetchall():
        columns = [c[1] for c in conn.execute(f"PRAGMA table_info({table})")]
        if "phone_mac" in columns:
            removed += conn.execute(f"DELETE FROM {table} WHERE phone_mac = ?", (mac,)).rowcount
    conn.commit()
    return removed


def latest_phone(conn: sqlite3.Connection) -> str | None:
    """The phone whose music was in use most recently: what the board shows
    when no phone is connected (at boot, before it reconnects)."""
    row = conn.execute(
        "SELECT phone_mac FROM tracks WHERE phone_mac NOT LIKE 'drive:%' AND phone_mac NOT LIKE 'source:%'"
        " GROUP BY phone_mac"
        " ORDER BY MAX(COALESCE(last_played_at, 0)) DESC, MAX(COALESCE(added_at, 0)) DESC LIMIT 1").fetchone()
    return row[0] if row else None


def number_duplicates(tracks: list) -> list:
    """[(title, dup, item_path)] in crawl order: the Nth copy of a title gets dup N-1."""
    seen = {}
    out = []
    for t in tracks:
        dup = seen.get(t["title"], 0)
        seen[t["title"]] = dup + 1
        out.append((t["title"], dup, t["item_path"]))
    return out


def upsert_tracks(conn: sqlite3.Connection, mac: str, tracks: list, log=None, now: float | None = None) -> int:
    """Stores a sync for one phone and removes songs no longer on it (so no
    board entry is left pointing at a play path that now belongs to another
    song). Songs this sync adds to an already-synced phone are stamped with
    `added_at`. Returns how many were removed."""
    numbered = number_duplicates(tracks)
    had_songs = conn.execute("SELECT 1 FROM tracks WHERE phone_mac=? LIMIT 1", (mac,)).fetchone() is not None
    added_at = (now if now is not None else time.time()) if had_songs else None
    conn.executemany(
        """
        INSERT INTO tracks (phone_mac, title, dup, item_path, added_at)
        VALUES (?, ?, ?, ?, ?)
        ON CONFLICT(phone_mac, title, dup) DO UPDATE SET item_path = excluded.item_path
        """,
        [(mac, title, dup, path, added_at) for title, dup, path in numbered],
    )
    stored = conn.execute("SELECT COUNT(*) FROM tracks WHERE phone_mac=?", (mac,)).fetchone()[0]
    removed = 0
    if len(numbered) >= stored * PRUNE_MIN_FRACTION:
        conn.execute("CREATE TEMP TABLE IF NOT EXISTS synced (title TEXT, dup INTEGER)")
        conn.execute("DELETE FROM synced")
        conn.executemany("INSERT INTO synced VALUES (?, ?)", [(t, d) for t, d, _ in numbered])
        removed = conn.execute(
            """
            DELETE FROM tracks WHERE phone_mac = ?
              AND NOT EXISTS (SELECT 1 FROM synced s WHERE s.title = tracks.title AND s.dup = tracks.dup)
            """,
            (mac,),
        ).rowcount
    elif log:
        log.warning("sync returned %d tracks but %d are stored -- not removing anything",
                    len(numbered), stored)
    conn.commit()
    return removed


def store_drive(conn: sqlite3.Connection, drive_id: str, tracks: list, log=None,
                label: str | None = None, now: float | None = None) -> int:
    """Stores a USB drive's songs (jb-source-local) under phone_mac
    "drive:<id>". Its tags are exact, so they go where a phone's deep crawl
    puts what the phone says (phone_artist/album/genre, album_track): they
    win over the iTunes guesses, which still bring the covers. The owner's
    edits (drive_edits, from the admin's Drives page) win over the tags.
    Returns how many songs were removed (no longer on the drive)."""
    now = now if now is not None else time.time()
    key = f"drive:{drive_id}"
    tracks = apply_drive_edits(conn, drive_id, tracks)
    first_scan = conn.execute("SELECT 1 FROM tracks WHERE phone_mac=? LIMIT 1", (key,)).fetchone() is None
    removed = upsert_tracks(conn, key, tracks, log, now=now)
    numbered = number_duplicates(tracks)
    by_key = {(t["title"], dup): t for t, (_, dup, _) in zip(tracks, numbered)}
    conn.executemany(
        """
        UPDATE tracks SET phone_artist = ?, phone_album = ?, phone_genre = ?, album_track = ?,
               enriched = CASE WHEN COALESCE(phone_artist, '') = COALESCE(?, '') THEN enriched ELSE 0 END
        WHERE phone_mac = ? AND title = ? AND dup = ?
        """,
        [(t.get("artist"), t.get("album"), t.get("genre"), t.get("album_track"), t.get("artist"),
          key, title, dup) for (title, dup), t in by_key.items()],
    )
    # No artist tag: a lookup by title alone is a guess (a jazz "After Hours"
    # came back as The Weeknd). Better a plain cover than a wrong one.
    conn.execute(
        """
        UPDATE tracks SET enriched = 1, popularity_checked = 1, artist = NULL, album = NULL, genre = NULL,
               artwork_url = NULL, lastfm_listeners = NULL
        WHERE phone_mac = ? AND phone_artist IS NULL
        """, (key,))
    # When the jukebox first found each song (the Drives page's New list).
    conn.execute("UPDATE tracks SET first_seen = ? WHERE phone_mac = ? AND first_seen IS NULL", (now, key))
    if first_scan:
        # A drive's first time: only its newest songs (by file date) count as
        # New on the screen, not a whole drive's worth.
        newest = sorted(tracks, key=lambda t: t.get("mtime") or 0, reverse=True)[:NEW_FROM_A_NEW_DRIVE]
        conn.executemany("UPDATE tracks SET added_at = ? WHERE phone_mac = ? AND item_path = ?",
                         [(now, key, t["item_path"]) for t in newest])
    conn.execute("INSERT INTO drive_info (drive, label, last_seen) VALUES (?, ?, ?)"
                 " ON CONFLICT(drive) DO UPDATE SET label = COALESCE(excluded.label, label), last_seen = excluded.last_seen",
                 (drive_id, label, now))
    conn.commit()
    return removed


def store_helper(conn: sqlite3.Connection, mac: str, tracks: list, playlists: list, log=None) -> int:
    """Stores the Juk3box Helper app's library (jb-source-helper) under
    phone_mac "helper:<device>". Like a drive's tags, the app's artist,
    album, genre and track number are exact (phone_*), and its dateAdded is
    the real Recently Added. Its covers are the app's own uploads, served
    by jb-ui at /covers/<key>.jpg; songs without one get an iTunes lookup.
    So do songs the app sends with no genre (most of them: iOS's library
    rarely fills it in), for the genre alone -- the app's cover stays.
    Playlists by title, as the deep crawl stores them. Returns how many
    songs were removed."""
    tracks = [t for t in tracks if t.get("title") and t.get("item_path")]
    removed = upsert_tracks(conn, mac, tracks, log)
    numbered = number_duplicates(tracks)
    conn.executemany(
        """
        UPDATE tracks SET phone_artist = ?, phone_album = ?, phone_genre = ?, album_track = ?,
               added_at = COALESCE(?, added_at),
               artwork_url = COALESCE(?, artwork_url),
               enriched = CASE WHEN ? IS NULL THEN enriched
                               WHEN ? IS NOT NULL OR looked_up IS NOT NULL THEN 1
                               ELSE 0 END
        WHERE phone_mac = ? AND title = ? AND dup = ?
        """,
        [(t.get("artist"), t.get("album"), t.get("genre"), t.get("album_track"), t.get("added_at"),
          f"/covers/{t['artwork_key']}.jpg" if t.get("artwork_key") else None, t.get("artwork_key"),
          t.get("genre"), mac, title, dup) for t, (title, dup, _) in zip(tracks, numbered)],
    )
    conn.execute("DELETE FROM playlists WHERE phone_mac=?", (mac,))
    conn.executemany(
        "INSERT INTO playlists (phone_mac, name, position, title) VALUES (?, ?, ?, ?)",
        [(mac, p["name"], i, title) for p in playlists if p.get("name")
         for i, title in enumerate(p.get("titles") or [])])
    conn.commit()
    return removed


def store_source(conn: sqlite3.Connection, source_id: str, tracks: list, log=None) -> int:
    """Stores a declared source's whole library (jb-source-records' learned
    sides, say) under phone_mac "source:<id>". Its tags are exact (phone_*),
    as a drive's are. A cover it sends (artwork_url, or artwork_key served
    at /covers/<key>.jpg) is kept and no lookup is made; a song with an
    artist and no cover gets the iTunes lookup; one with no artist gets
    none (a title alone is a guess). Returns how many songs were removed."""
    key = f"source:{source_id}"
    tracks = [t for t in tracks if isinstance(t, dict) and t.get("title") and t.get("item_path")]
    removed = upsert_tracks(conn, key, tracks, log)
    numbered = number_duplicates(tracks)

    def cover(t):
        if t.get("artwork_url"):
            return t["artwork_url"]
        return f"/covers/{t['artwork_key']}.jpg" if t.get("artwork_key") else None

    conn.executemany(
        """
        UPDATE tracks SET phone_artist = ?, phone_album = ?, phone_genre = ?, album_track = ?,
               artwork_url = COALESCE(?, artwork_url),
               enriched = CASE WHEN ? IS NOT NULL THEN 1
                               WHEN COALESCE(phone_artist, '') = COALESCE(?, '') THEN enriched ELSE 0 END
        WHERE phone_mac = ? AND title = ? AND dup = ?
        """,
        [(t.get("artist"), t.get("album"), t.get("genre"), t.get("album_track"), cover(t), cover(t),
          t.get("artist"), key, title, dup) for t, (title, dup, _) in zip(tracks, numbered)],
    )
    conn.execute(
        """
        UPDATE tracks SET enriched = 1, popularity_checked = 1
        WHERE phone_mac = ? AND phone_artist IS NULL
        """, (key,))
    conn.commit()
    return removed


def queue_genre_lookups(conn: sqlite3.Connection) -> int:
    """App songs stored before their genre was looked up (they were marked
    done because the app sent a cover; 924 of 926 had no genre, so Browse
    by Genre showed Rock and Pop): queue them for the lookup. Once each:
    after it, looked_up is set. Returns how many were queued."""
    n = conn.execute(
        """
        UPDATE tracks SET enriched = 0
        WHERE phone_mac LIKE 'helper:%' AND enriched = 1 AND looked_up IS NULL
          AND phone_genre IS NULL AND genre IS NULL
        """).rowcount
    conn.commit()
    return n


def store_phone_tags(conn: sqlite3.Connection, mac: str, tracks: list) -> int:
    """A Bluetooth sync's own details for each song. BlueZ 5.82 asks for
    each song's artist, album and track number with its title (the Pi 4's
    BlueZ 5.66 asked for titles alone). An iPhone sends none of them (every
    sync on 2026-11-01: titles only); a phone that does gives exact ones,
    like a drive's tags: they go where the deep crawl's do (phone_*), and
    win over the iTunes guesses. A song whose artist this changes is looked
    up again, by artist and title (a title alone often found a different
    song: the wrong genre, the wrong cover). Details the phone left out
    keep what's stored. Returns how many songs got an artist they didn't
    have."""
    numbered = number_duplicates(tracks)
    rows = [(t["artist"], t.get("album"), t.get("track_number"), t["artist"], mac, title, dup)
            for t, (title, dup, _) in zip(tracks, numbered) if t.get("artist")]
    before = conn.total_changes
    conn.executemany(
        """
        UPDATE tracks SET phone_artist = ?, phone_album = COALESCE(?, phone_album),
               album_track = COALESCE(?, album_track), enriched = 0, popularity_checked = 0
        WHERE COALESCE(phone_artist, '') != ? AND phone_mac = ? AND title = ? AND dup = ?
        """, rows)
    changed = conn.total_changes - before
    # Album and track number on their own (the artist was already right).
    conn.executemany(
        """
        UPDATE tracks SET phone_album = COALESCE(?, phone_album), album_track = COALESCE(?, album_track)
        WHERE phone_mac = ? AND title = ? AND dup = ?
          AND (COALESCE(phone_album, '') != COALESCE(?, phone_album, '')
               OR COALESCE(album_track, -1) != COALESCE(?, album_track, -1))
        """, [(album, track, m, title, dup, album, track) for _, album, track, _, m, title, dup in rows])
    conn.commit()
    return changed


def helper_tags(conn: sqlite3.Connection) -> dict:
    """The Juk3box Helper app's exact artist, album, genre and track number
    for each title, from every phone's app (several copies of a title stay
    apart). The genre is the app's own, else its lookup's: the app's songs
    are looked up by artist and title, a Bluetooth song by its title alone
    (an iPhone sends nothing else), so the app's is the better guess."""
    out: dict[str, list[dict]] = {}
    for title, artist, album, genre, track in conn.execute(
            "SELECT title, phone_artist, phone_album, COALESCE(phone_genre, genre), album_track FROM tracks"
            " WHERE phone_mac LIKE 'helper:%' AND phone_artist IS NOT NULL"):
        out.setdefault(title, []).append({"artist": artist, "album": album, "genre": genre, "album_track": track})
    return out


def borrowed_tags(exact: dict, title: str, guess: str | None) -> dict | None:
    """A Bluetooth song's real tags, borrowed from the app's copy of it: the
    only copy of that title, or the one whose artist matches the iTunes
    guess. Bluetooth alone gives titles, so without the app these stay
    guesses. Fields the app left empty keep the guess."""
    copies = exact.get(title) or []
    if len(copies) > 1:
        copies = [c for c in copies if guess and c["artist"].casefold() == guess.casefold()]
    if not copies:
        return None
    return {k: v for k, v in copies[0].items() if v is not None}


EDIT_FIELDS = ("title", "artist", "album", "genre", "album_track")


def apply_drive_edits(conn: sqlite3.Connection, drive_id: str, tracks: list) -> list:
    """The drive's songs with the owner's edits on top of their tags."""
    edits = {row[0]: dict(zip(EDIT_FIELDS, row[1:])) for row in conn.execute(
        f"SELECT path, {', '.join(EDIT_FIELDS)} FROM drive_edits WHERE drive = ?", (drive_id,))}
    if not edits:
        return tracks
    prefix = f"drive:{drive_id}/"
    out = []
    for t in tracks:
        e = edits.get(str(t.get("item_path", ""))[len(prefix):])
        out.append({**t, **{k: v for k, v in e.items() if v not in (None, "")}} if e else t)
    return out


def edit_drive_song(conn: sqlite3.Connection, item_path: str, fields: dict, file_title: str | None = None) -> bool:
    """Saves the owner's edit of a drive song (empty = use the file's tag;
    all empty = no edit). A changed title keeps the song's play count (its
    row is renamed, to the file's own title when the edit is undone)."""
    if not isinstance(item_path, str) or not item_path.startswith("drive:"):
        return False
    drive_id, _, path = item_path[len("drive:"):].partition("/")
    clean = {}
    for k in EDIT_FIELDS:
        v = fields.get(k)
        if k == "album_track":
            try:
                v = int(v) if v not in (None, "") else None
            except (TypeError, ValueError):
                v = None
        else:
            v = str(v).strip()[:300] if v not in (None, "") else None
        clean[k] = v
    new_title = clean["title"] or file_title
    if new_title:
        try:
            conn.execute("UPDATE tracks SET title = ? WHERE phone_mac = ? AND item_path = ?",
                         (new_title, f"drive:{drive_id}", item_path))
        except sqlite3.IntegrityError:
            pass        # another copy has that title: the next store renumbers
    if all(v is None for v in clean.values()):
        conn.execute("DELETE FROM drive_edits WHERE drive = ? AND path = ?", (drive_id, path))
        conn.commit()
        return True
    conn.execute(
        f"INSERT INTO drive_edits (drive, path, {', '.join(EDIT_FIELDS)}, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)"
        f" ON CONFLICT(drive, path) DO UPDATE SET {', '.join(f'{k} = excluded.{k}' for k in EDIT_FIELDS)},"
        " updated_at = excluded.updated_at",
        (drive_id, path, *[clean[k] for k in EDIT_FIELDS], time.time()))
    conn.commit()
    return True


def forget_drive(conn: sqlite3.Connection, drive_id: str) -> int:
    """Removes everything stored about a drive: its songs, play counts and edits."""
    n = conn.execute("DELETE FROM tracks WHERE phone_mac = ?", (f"drive:{drive_id}",)).rowcount
    conn.execute("DELETE FROM drive_edits WHERE drive = ?", (drive_id,))
    conn.execute("DELETE FROM drive_info WHERE drive = ?", (drive_id,))
    conn.commit()
    return n


class LookupRefused(RuntimeError):
    """iTunes answered with an error (403/429: too many calls; 5xx): try
    again later. Not "no such song", which comes back as 200 with no results."""


async def lookup_itunes(session: aiohttp.ClientSession, title: str, artist: str | None = None) -> dict | None:
    """Best iTunes match for a song. With the phone's real artist known,
    searches title + artist and prefers a result by that artist (title-only
    searches pick a different song with the same name too often)."""
    term = f"{title} {_search_terms(title, artist)[1]}" if artist else title
    params = {"term": term, "media": "music", "entity": "song", "limit": 5 if artist else 1}
    async with session.get(
        "https://itunes.apple.com/search", params=params, timeout=aiohttp.ClientTimeout(total=10)
    ) as resp:
        if resp.status != 200:
            # Was "no match", for good: a song looked up while Apple was
            # refusing calls never got a cover or genre.
            raise LookupRefused(f"iTunes answered {resp.status}")
        # itunes.apple.com returns Content-Type: text/javascript (a JSONP-era
        # leftover), not application/json -- aiohttp's strict check rejects
        # that by default.
        data = await resp.json(content_type=None)
        results = data.get("results", [])
        if not results:
            return None
        r = results[0]
        if artist:
            lead = _search_terms(title, artist)[1].casefold()
            r = next((x for x in results if lead in (x.get("artistName") or "").casefold()), r)
        artwork = r.get("artworkUrl100", "")
        if artwork:
            artwork = artwork.replace("100x100bb", "600x600bb")
        return {
            "artist": r.get("artistName"),
            "album": r.get("collectionName"),
            "genre": r.get("primaryGenreName"),
            "artwork_url": artwork,
        }


def _search_terms(title: str, artist: str) -> tuple[str, str]:
    """Strip "(feat. X)" / "[Remix]"-style extras from the title and keep only
    the lead artist -- confirmed live to take Last.fm matching from 16/20 to
    19/20 on a sample of this library."""
    clean_title = re.sub(r"\s*[\(\[].*?[\)\]]", "", title).strip() or title
    main_artist = re.split(r" feat\.? | featuring | & |, | and ", artist, flags=re.I)[0]
    return clean_title, main_artist


async def lookup_lastfm(session: aiohttp.ClientSession, api_key: str, title: str, artist: str) -> int | None:
    """Returns the song's global Last.fm listener count, or None if Last.fm
    has no such track. Raises on network/API failure (caller retries).
    track.getInfo aggregates every version of a song and autocorrects
    spelling, unlike per-recording scores (Deezer's rank was tried first and
    was noticeably noisier)."""
    clean_title, main_artist = _search_terms(title, artist)
    params = {
        "method": "track.getInfo", "api_key": api_key, "format": "json",
        "track": clean_title, "artist": main_artist, "autocorrect": 1,
    }
    async with session.get(
        "https://ws.audioscrobbler.com/2.0/", params=params, timeout=aiohttp.ClientTimeout(total=10)
    ) as resp:
        data = await resp.json(content_type=None)
    if "track" in data:
        return int(data["track"].get("listeners") or 0)
    if data.get("error") == 6:  # "Track not found" -- a real answer, not a failure
        return None
    raise RuntimeError(f"Last.fm error: {data.get('error')} {data.get('message')}")


class Snapshots:
    """Publishes the library snapshot, skipping it when nothing changed.

    The snapshot is the whole library in one retained message (~365KB for
    ~900 tracks) -- cheap to send once, but every subscriber (the kiosk UI
    especially) re-parses and re-renders all of it, so it must only go out
    when the data actually changed, never on a timer."""

    def __init__(self, bus: Bus, conn: sqlite3.Connection, log):
        self.bus = bus
        self.conn = conn
        self.log = log
        self._last_payload: str | None = None
        self._last_playlists: str | None = None
        self._last_albums: str | None = None
        self._last_drives: str | None = None
        self._last_catalog: str | None = None
        # Whose music: the connected phone's, else the last one in use.
        # Only one phone's library at a time -- another phone's songs
        # can't be played on this one.
        self.mac: str | None = latest_phone(conn)
        # USB drives plugged in now (jb-source-local): their songs are
        # always shown too, alongside the phone's (stored as phone_mac
        # "drive:<id>"). A pulled drive's rows stay, for its play counts.
        self.drives: list[str] = []
        # Declared sources that sent their whole library (phone_mac
        # "source:<id>"): always shown, like drives.
        self.sources: list[str] = []

    async def publish(self) -> None:
        """Whole library sorted by title -- the UI slices/sorts client-side.
        artist/album/genre are the phone's own (deep crawl) where known, the
        iTunes guess otherwise. album_track = position in the album;
        album_rank = the album's place in the phone's Recently Added (0 =
        newest), for ordering the New row. Also publishes the playlists."""
        rows = self.conn.execute(
            """
            SELECT t.title, COALESCE(t.phone_artist, t.artist), COALESCE(t.phone_album, t.album),
                   COALESCE(t.phone_genre, t.genre), t.artwork_url, t.item_path,
                   t.lastfm_listeners, t.play_count, t.last_played_at, t.added_at, t.favorite,
                   t.album_track, r.rank,
                   t.phone_artist IS NULL AND t.phone_mac NOT LIKE 'helper:%' AND t.phone_mac NOT LIKE 'drive:%'
                   AND t.phone_mac NOT LIKE 'source:%',
                   t.artist, t.disliked
            FROM tracks t
            -- By the phone's album name where the deep crawl gave one, else the
            -- lookup's (they're the same for most albums): the phone's Recently
            -- Added order reaches far more songs than the crawled ones.
            LEFT JOIN album_recent r ON r.phone_mac = t.phone_mac AND r.album = COALESCE(t.phone_album, t.album)
            WHERE (t.phone_mac NOT LIKE 'drive:%' AND (? IS NULL OR t.phone_mac = ?))
               OR t.phone_mac IN (SELECT value FROM json_each(?))
            ORDER BY t.title COLLATE NOCASE
            """, (self.mac, self.mac, json.dumps(self.drives + self.sources))
        ).fetchall()
        tracks = [
            {
                "title": r[0], "artist": r[1], "album": r[2], "genre": r[3],
                "artwork_url": r[4], "item_path": r[5],
                "popularity": r[6], "play_count": r[7] or 0, "last_played_at": r[8],
                "added_at": r[9], "favorite": bool(r[10]), "thumbs_down": bool(r[15]),
                "album_track": r[11], "album_rank": r[12],
            }
            for r in rows
        ]
        if any(r[13] for r in rows):
            exact = helper_tags(self.conn)
            for t, r in zip(tracks, rows):
                if r[13]:
                    t.update(borrowed_tags(exact, r[0], r[14]) or {})
        payload = {"tracks": tracks}
        serialized = json.dumps(payload)
        if serialized != self._last_payload:
            await self.bus.publish("jukebox/jb-library/tracks", payload, retain=True)
            self._last_payload = serialized
            self.log.info("published snapshot: %d tracks", len(tracks))
        playlists = {"playlists": read_playlists(self.conn, self.mac)}
        serialized = json.dumps(playlists)
        if serialized != self._last_playlists:
            await self.bus.publish("jukebox/jb-library/playlists", playlists, retain=True)
            self._last_playlists = serialized
            self.log.info("published %d playlists", len(playlists["playlists"]))
        # The helper app's albums come from its songs' tags, as a drive's do.
        from_tags = self.drives + self.sources + ([self.mac] if (self.mac or "").startswith("helper:") else [])
        albums = add_drive_albums(self.conn, read_albums(self.conn, self.mac), from_tags)
        serialized = json.dumps(albums)
        if serialized != self._last_albums:
            await self.bus.publish("jukebox/jb-library/albums", albums, retain=True)
            self._last_albums = serialized
            self.log.info("published %d albums (%d opened)", len(albums["albums"]), len(albums["contents"]))
        drives = read_drives(self.conn, self.drives)
        serialized = json.dumps(drives)
        if serialized != self._last_drives:
            await self.bus.publish("jukebox/jb-library/drives", drives, retain=True)
            self._last_drives = serialized
            await self.bus.publish("jukebox/jb-library/drives-in", {"drives": [
                {"id": d["id"], "label": d["label"], "song_count": d["song_count"]}
                for d in drives["drives"] if d["attached"] and d["song_count"]]}, retain=True)
        # Apple Music songs played here: beside the library, never in it.
        played = {"v": 1, "tracks": read_catalog_plays(self.conn)}
        serialized = json.dumps(played)
        if serialized != self._last_catalog:
            await self.bus.publish("jukebox/jb-library/catalog-plays", played, retain=True)
            self._last_catalog = serialized


async def enrichment_loop(snapshots: Snapshots, wake: asyncio.Event, lastfm_key: str | None, log) -> None:
    """Background enrichment, in two passes per track, then sleeps until a
    new sync adds more (no polling). Needs internet, not the phone, so it
    also finishes any leftover work from before a restart.
      1. iTunes: artist/album/genre/art (needs only the title).
      2. Last.fm: global popularity (needs the artist from pass 1). Skipped
         entirely if no lastfm_api_key is configured."""
    conn = get_db()
    dirty = False
    last_publish = time.monotonic()
    failures = 0
    if not lastfm_key:
        log.warning("no lastfm_api_key configured -- popularity (Top 100) lookups disabled")
    async with aiohttp.ClientSession() as session:
        while True:
            # A first-time sync of a big library takes a while to enrich --
            # show progress on the board occasionally, not per track.
            if dirty and time.monotonic() - last_publish >= ENRICH_PUBLISH_INTERVAL_S:
                await snapshots.publish()
                dirty = False
                last_publish = time.monotonic()

            # The songs on the board first (the phone that has the jukebox),
            # newest first: those are the ones being looked at.
            row = conn.execute(
                "SELECT phone_mac, title, dup, phone_artist FROM tracks WHERE enriched = 0"
                " ORDER BY phone_mac = ? DESC, COALESCE(added_at, 0) DESC LIMIT 1", (snapshots.mac,)
            ).fetchone()
            if row is not None:
                mac, title, dup, phone_artist = row
                found = await _enrich_itunes(conn, session, mac, title, log, dup, phone_artist)
                if found is None:
                    # Refused or unreachable: wait, longer each time in a row.
                    failures += 1
                    await asyncio.sleep(min(ENRICH_RETRY_DELAY_S * 2 ** (failures - 1), ENRICH_RETRY_MAX_S))
                    continue
                failures = 0
                dirty |= found
                await asyncio.sleep(ENRICH_DELAY_S)
                continue

            row = conn.execute(
                "SELECT phone_mac, title, COALESCE(phone_artist, artist) FROM tracks"
                " WHERE enriched = 1 AND popularity_checked = 0 LIMIT 1"
            ).fetchone() if lastfm_key else None
            if row is not None:
                dirty |= await _enrich_lastfm(conn, session, lastfm_key, *row, log)
                await asyncio.sleep(LASTFM_DELAY_S)
                continue

            if dirty:
                await snapshots.publish()
                dirty = False
                last_publish = time.monotonic()
                log.info("enrichment complete")
            wake.clear()
            await wake.wait()


async def _enrich_itunes(conn, session, mac: str, title: str, log, dup: int = 0,
                         phone_artist: str | None = None) -> bool | None:
    """Returns whether any displayed data changed, or None if the lookup
    failed (the caller waits before the next). Without the phone's
    artist, every copy of the title gets the same title-only match (as
    before); with it, just this copy, matched by artist + title. A cover
    of the app's own (/covers/) is kept: the lookup only adds the genre."""
    where = "phone_mac=:mac AND title=:title" + (" AND dup=:dup" if phone_artist else "")
    try:
        info = await lookup_itunes(session, title, phone_artist)
    except LookupRefused as e:
        # Apple asking us to slow down (or a hiccup on their side) -- leave
        # enriched=0 so it gets retried, instead of giving up on the song.
        log.warning("iTunes lookup for %r refused (%s), will retry later", title, e)
        return None
    except Exception:
        # A real failure (network, API hiccup) -- leave enriched=0
        # so it gets retried later instead of permanently giving up.
        log.exception("iTunes lookup failed for %r, will retry later", title)
        return None
    keys = {"mac": mac, "title": title, "dup": dup, "now": time.time()}
    if info:
        conn.execute(
            f"""
            UPDATE tracks SET artist=:artist, album=:album, genre=:genre,
                artwork_url=CASE WHEN artwork_url LIKE '/covers/%' THEN artwork_url ELSE :artwork_url END,
                enriched=1, looked_up=:now
            WHERE {where}
            """,
            {**info, **keys},
        )
    else:
        # Successful lookup, genuinely no match -- done, not a retry case.
        conn.execute(f"UPDATE tracks SET enriched=1, looked_up=:now WHERE {where}", keys)
    conn.commit()
    return bool(info)


async def _enrich_lastfm(conn, session, api_key: str, mac: str, title: str, artist: str | None, log) -> bool:
    """Returns whether any displayed data changed."""
    listeners = None
    if artist:  # without an artist there's nothing reliable to look up
        try:
            listeners = await lookup_lastfm(session, api_key, title, artist)
        except Exception:
            log.exception("Last.fm lookup failed for %r, will retry later", title)
            await asyncio.sleep(ENRICH_RETRY_DELAY_S)
            return False
    conn.execute(
        "UPDATE tracks SET lastfm_listeners=?, popularity_checked=1 WHERE phone_mac=? AND title=?",
        (listeners, mac, title),
    )
    conn.commit()
    return listeners is not None


def set_thumbs(conn: sqlite3.Connection, title: str, artist: str | None, value: str | None) -> int:
    """Gives a song a thumbs up ("up"), a thumbs down ("down") or neither
    (None); a song has one or the other. The Now Playing overlay only
    knows the title and artist: with repeated titles, the copies whose
    artist matches are marked, else every copy. Returns rows changed."""
    up, down = (1 if value == "up" else 0), (1 if value == "down" else 0)
    rows = conn.execute("SELECT phone_mac, dup, artist FROM tracks WHERE title = ?", (title,)).fetchall()
    matching = [r for r in rows if artist and r[2] and r[2].casefold() == artist.casefold()] or rows
    conn.executemany(
        "UPDATE tracks SET favorite = ?, disliked = ? WHERE phone_mac = ? AND title = ? AND dup = ?",
        [(up, down, mac, title, dup) for mac, dup, _ in matching],
    )
    conn.commit()
    return len(matching)


class PlayTracker:
    """Counts jukebox plays from jb-source-phone's now-playing stream.

    One play = one continuous playthrough that reaches PLAY_COUNT_THRESHOLD_MS.
    A new playthrough starts when the title changes or the position jumps
    backwards (the same song restarted or replayed)."""

    def __init__(self, conn: sqlite3.Connection, log):
        self.conn = conn
        self.log = log
        self.mac: str | None = None
        self._title: str | None = None
        self._last_pos = 0
        self._counted = False
        self._first_update = True

    def on_connected(self, payload: dict) -> None:
        self.mac = payload.get("mac") if payload.get("connected") else None

    def on_now_playing(self, np: dict) -> bool:
        """Returns True when this update recorded a play."""
        title, pos = np.get("title"), np.get("position_ms") or 0
        if self._first_update:
            # Joined mid-song (e.g. this service restarted on a deploy): that
            # playthrough may already have been counted before the restart,
            # so don't count it again -- an occasional missed count beats
            # inflating one on every restart.
            self._first_update = False
            self._title, self._last_pos = title, pos
            self._counted = pos >= PLAY_COUNT_THRESHOLD_MS
            return False
        if title != self._title or pos < self._last_pos - 5_000:
            self._title, self._counted = title, False
        self._last_pos = pos
        if (self._counted or not title or not self.mac
                or np.get("status") != "playing" or pos < PLAY_COUNT_THRESHOLD_MS):
            return False
        self._counted = True
        return self.record(title, np)

    def record(self, title: str, np: dict) -> bool:
        """One play of what's playing, in the library."""
        dup = self._which_copy(title, np.get("artist"))
        if dup is None:
            return False
        self.conn.execute(
            "UPDATE tracks SET play_count = play_count + 1, last_played_at = ?"
            " WHERE phone_mac = ? AND title = ? AND dup = ?",
            (time.time(), self.mac, title, dup),
        )
        self.conn.commit()
        self.log.info("counted play: %s (copy %d)", title, dup)
        return True

    def _which_copy(self, title, artist):
        """With duplicate titles, count the copy whose artist matches what's
        actually playing; otherwise the first copy. None if not in the library."""
        rows = self.conn.execute(
            "SELECT dup, artist FROM tracks WHERE phone_mac = ? AND title = ? ORDER BY dup",
            (self.mac, title),
        ).fetchall()
        if not rows:
            return None
        for dup, stored_artist in rows:
            if artist and stored_artist and stored_artist.casefold() == artist.casefold():
                return dup
        return rows[0][0]


class CatalogPlays(PlayTracker):
    """Counts plays of Apple Music songs (jb-source-helper's now-playing with
    an item_path "helper:<device>/catalog:<id>"), the same way, into
    catalog_plays instead of the library."""

    def __init__(self, conn: sqlite3.Connection, log):
        super().__init__(conn, log)
        self.mac = "catalog"            # any phone: the song is Apple's, not a library's

    def record(self, title: str, np: dict) -> bool:
        path = str(np.get("item_path") or "")
        song_id = path.rpartition("/catalog:")[2] if "/catalog:" in path else ""
        if not song_id:
            return False
        duration = np.get("duration_ms")
        self.conn.execute(
            """
            INSERT INTO catalog_plays (song_id, title, artist, album, genre, artwork_url, item_path, duration_ms,
                                       play_count, last_played_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
            ON CONFLICT(song_id) DO UPDATE SET
                title = excluded.title, artist = COALESCE(excluded.artist, artist),
                album = COALESCE(excluded.album, album), genre = COALESCE(excluded.genre, genre),
                artwork_url = COALESCE(excluded.artwork_url, artwork_url), item_path = excluded.item_path,
                duration_ms = COALESCE(excluded.duration_ms, duration_ms),
                play_count = play_count + 1, last_played_at = excluded.last_played_at
            """,
            (song_id, title, np.get("artist"), np.get("album"), np.get("genre"), np.get("artwork_url"), path,
             duration if isinstance(duration, int) else None, time.time()))
        self.conn.commit()
        self.log.info("counted play: %s (Apple Music)", title)
        return True


def read_catalog_plays(conn: sqlite3.Connection) -> list:
    """The Apple Music songs played here, newest first, as tracks (with
    catalog: true) for the screen's Recents and Most Played."""
    rows = conn.execute(
        "SELECT title, artist, album, genre, artwork_url, item_path, duration_ms, play_count, last_played_at"
        " FROM catalog_plays ORDER BY last_played_at DESC LIMIT ?", (CATALOG_PLAYS_SHOWN,)).fetchall()
    return [{"title": r[0], "artist": r[1], "album": r[2], "genre": r[3], "artwork_url": r[4], "item_path": r[5],
             "duration_ms": r[6], "play_count": r[7] or 0, "last_played_at": r[8], "catalog": True}
            for r in rows]


async def main() -> None:
    log = jb_logging.setup(SERVICE_NAME)
    cfg = config.load(SERVICE_NAME)
    conn = get_db()

    async with Bus(SERVICE_NAME, host=cfg["mqtt_host"], port=cfg["mqtt_port"]) as bus:
        log.info("connected to bus at %s:%s", cfg["mqtt_host"], cfg["mqtt_port"])
        # Subscribe first: crawl-result and connected are retained, so if
        # jb-source-phone already synced a connected phone before we started,
        # we get it now. (All subscriptions share one message stream.)
        messages = await bus.subscribe("jukebox/jb-source-phone/crawl-result")
        await bus.subscribe("jukebox/jb-source-phone/connected")
        await bus.subscribe("jukebox/jb-source-phone/forgotten")
        await bus.subscribe("jukebox/jb-source-phone/now-playing")
        await bus.subscribe(f"jukebox/{SERVICE_NAME}/cmd")
        await bus.subscribe("jukebox/jb-crawl/result")
        # USB drives: their songs, and what they're playing (for play counts).
        await bus.subscribe("jukebox/jb-source-local/library")
        await bus.subscribe("jukebox/jb-source-local/now-playing")
        # The Juk3box Helper app (jb-source-helper): another phone, keyed
        # "helper:<device>", with its library sent whole.
        await bus.subscribe("jukebox/jb-source-helper/library")
        await bus.subscribe("jukebox/jb-source-helper/connected")
        await bus.subscribe("jukebox/jb-source-helper/forgotten")
        await bus.subscribe("jukebox/jb-source-helper/now-playing")
        # Whose songs the board shows: the phone that has the jukebox, Bluetooth
        # or the app (jb-core's phone_choice.py: the cabinet's Sources button).
        await bus.subscribe("jukebox/jb-core/source")
        for topic in (*WHOLE_LIBRARIES, *WHOLE_NOW_PLAYING):
            await bus.subscribe(topic)
        asyncio.create_task(bus.run_heartbeat())

        # Serve the cached library right away -- at boot there's usually no
        # phone connected yet, and we never ask for a crawl ourselves.
        # jb-source-phone (the connection manager) syncs when a phone connects.
        snapshots = Snapshots(bus, conn, log)
        await snapshots.publish()
        queued = queue_genre_lookups(conn)
        if queued:
            log.info("%d app songs have no genre: looking them up", queued)

        wake = asyncio.Event()
        wake.set()  # pick up any enrichment left over from before a restart
        asyncio.create_task(enrichment_loop(snapshots, wake, cfg.get("lastfm_api_key"), log))
        plays = PlayTracker(conn, log)
        drive_plays = PlayTracker(conn, log)   # its mac follows the song playing
        helper_plays = PlayTracker(conn, log)
        catalog_plays = CatalogPlays(conn, log)   # Apple Music songs, from the helper app
        source_plays: dict[str, PlayTracker] = {}   # a whole-library source's, by id
        last_drives: dict = {}

        async for topic, payload in messages:
            if topic.endswith("/cmd"):
                if payload.get("action") == "edit_drive_song":
                    item_path = payload.get("item_path")
                    file_title = next((t.get("title") for t in last_drives.get("tracks") or []
                                       if t.get("item_path") == item_path), None)
                    if edit_drive_song(conn, item_path, payload.get("fields") or {}, file_title):
                        drive_id = item_path[len("drive:"):].partition("/")[0]
                        songs = [t for t in last_drives.get("tracks") or []
                                 if str(t.get("item_path", "")).startswith(f"drive:{drive_id}/")]
                        if songs:
                            store_drive(conn, drive_id, songs, log)
                        log.info("edited %s", item_path)
                        await snapshots.publish()
                        wake.set()   # a new artist: look its cover up again
                    continue
                if payload.get("action") == "forget_drive" and payload.get("id"):
                    if f"drive:{payload['id']}" in snapshots.drives:
                        log.warning("not forgetting drive %s: it's plugged in", payload["id"])
                    else:
                        log.info("forgot drive %s: %d songs", payload["id"], forget_drive(conn, payload["id"]))
                        await snapshots.publish()
                    continue
                if payload.get("action") in ("thumbs", "favorite") and payload.get("title"):
                    # "favorite" (value true/false): themes and apps from before thumbs.
                    value = payload.get("value")
                    if payload["action"] == "favorite":
                        value = "up" if value else None
                    elif value not in ("up", "down"):
                        value = None
                    n = set_thumbs(conn, payload["title"], payload.get("artist"), value)
                    log.info("thumbs %s: %s (%d rows)", value or "cleared", payload["title"], n)
                    await snapshots.publish()
                continue
            if topic == "jukebox/jb-core/source":
                active = (payload or {}).get("active") or {}
                if active.get("id") and active["id"] != snapshots.mac:
                    snapshots.mac = active["id"]
                    log.info("showing the library of %s (%s)", active.get("name") or active["id"], active.get("kind"))
                    await snapshots.publish()
                continue
            if topic in WHOLE_LIBRARIES:
                sid = WHOLE_LIBRARIES[topic]
                if isinstance(payload.get("tracks"), list):
                    removed = store_source(conn, sid, payload["tracks"], log)
                    key = f"source:{sid}"
                    if key not in snapshots.sources:
                        snapshots.sources.append(key)
                    log.info("%s: %d songs (removed %d)", sid, len(payload["tracks"]), removed)
                    await snapshots.publish()
                    wake.set()   # covers for songs that came without one
                continue
            if topic in WHOLE_NOW_PLAYING:
                sid = WHOLE_NOW_PLAYING[topic]
                tracker = source_plays.setdefault(sid, PlayTracker(conn, log))
                tracker.mac = f"source:{sid}"
                if tracker.on_now_playing(payload):
                    await snapshots.publish()
                continue
            if topic.startswith("jukebox/jb-source-helper/"):
                device = payload.get("device_id")
                mac = f"helper:{device}" if device else None
                if topic.endswith("/library"):
                    if mac and isinstance(payload.get("tracks"), list):
                        removed = store_helper(conn, mac, payload["tracks"], payload.get("playlists") or [], log)
                        log.info("helper app %s: %d songs (removed %d)", payload.get("name") or device,
                                 len(payload["tracks"]), removed)
                        if snapshots.mac == mac:
                            await snapshots.publish()
                        wake.set()   # covers and popularity for new songs
                elif topic.endswith("/connected"):
                    helper_plays.mac = mac if payload.get("connected") else None
                elif topic.endswith("/forgotten"):
                    mac = payload.get("mac")
                    if isinstance(mac, str) and mac.startswith("helper:"):
                        log.info("forgot helper phone %s: removed %d stored rows", mac, forget_phone(conn, mac))
                        if snapshots.mac == mac:
                            snapshots.mac = latest_phone(conn)
                        await snapshots.publish()
                elif topic.endswith("/now-playing"):
                    plays_of = catalog_plays if "/catalog:" in str(payload.get("item_path") or "") else helper_plays
                    if plays_of.on_now_playing(payload):
                        await snapshots.publish()
                continue
            if topic.endswith("/connected"):
                plays.on_connected(payload)
                continue
            if topic.endswith("/forgotten"):
                mac = payload.get("mac")
                if mac:
                    n = forget_phone(conn, mac)
                    log.info("forgot phone %s: removed %d stored rows", mac, n)
                    if snapshots.mac == mac:
                        snapshots.mac = latest_phone(conn)
                    await snapshots.publish()
                continue
            if topic == "jukebox/jb-source-local/library":
                last_drives = payload    # for re-storing a drive after an edit
                attached = []
                for drive in payload.get("drives") or []:
                    if not drive.get("id"):
                        continue
                    if drive.get("scanning"):
                        attached.append(f"drive:{drive['id']}")   # what it had, until the scan ends
                        continue
                    songs = [t for t in payload.get("tracks") or []
                             if t.get("title") and str(t.get("item_path", "")).startswith(f"drive:{drive['id']}/")]
                    removed = store_drive(conn, drive["id"], songs, log, label=drive.get("label") or None)
                    attached.append(f"drive:{drive['id']}")
                    log.info("drive %s: %d songs (removed %d no longer on it)", drive["id"], len(songs), removed)
                if attached != snapshots.drives:
                    log.info("drives shown: %s", ", ".join(attached) or "none")
                snapshots.drives = attached
                await snapshots.publish()
                wake.set()   # covers for new songs
                continue
            if topic == "jukebox/jb-source-local/now-playing":
                item_path = str(payload.get("item_path") or "")
                if item_path.startswith("drive:"):
                    drive_plays.mac = "drive:" + item_path[len("drive:"):].partition("/")[0]
                if drive_plays.on_now_playing(payload):
                    await snapshots.publish()
                continue
            if topic.endswith("/now-playing"):
                if plays.on_now_playing(payload):
                    await snapshots.publish()  # once per counted play
                continue
            if topic == "jukebox/jb-crawl/result":
                # One branch of the deep crawl. Confirm it either way, so
                # jb-crawl only counts the branch done once it's stored.
                ack = {k: payload.get(k) for k in ("mac", "branch", "cycle")}
                try:
                    n = store_deep(conn, payload["mac"], payload["branch"], payload["data"])
                    log.info("stored deep crawl %s for %s (%d changes)", payload["branch"], payload["mac"], n)
                    await bus.publish(f"jukebox/{SERVICE_NAME}/deep-ack", {**ack, "ok": True})
                    await snapshots.publish()
                    wake.set()   # re-look-up covers for songs whose real artist is now known
                except Exception:
                    log.exception("couldn't store deep crawl %s", payload.get("branch"))
                    await bus.publish(f"jukebox/{SERVICE_NAME}/deep-ack", {**ack, "ok": False})
                continue
            mac = payload.get("mac")
            tracks = payload.get("tracks")
            if not mac or tracks is None:
                continue
            removed = upsert_tracks(conn, mac, tracks, log)
            tagged = store_phone_tags(conn, mac, tracks)
            total = conn.execute(
                "SELECT COUNT(*) FROM tracks WHERE phone_mac=?", (mac,)
            ).fetchone()[0]
            log.info("stored %d tracks for %s (sync returned %d, removed %d no longer on the phone,"
                     " %d got the phone's own artist)", total, mac, len(tracks), removed, tagged)
            await snapshots.publish()
            wake.set()


if __name__ == "__main__":
    asyncio.run(main())
