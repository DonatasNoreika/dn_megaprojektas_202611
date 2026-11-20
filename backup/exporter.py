"""Vartotojo duomenų eksportas į paprastą SQLite failą (+ failai į ZIP)."""
import sqlite3
import zipfile

from django.core.files.storage import default_storage
from django.utils import timezone

from bands.models import AlbumTrack, Band, SetlistSong, Song
from inventory.models import Item, Location
from storyteller.models import Listener, Story, Telling

FORMAT_NAME = "megaprojektas"
FORMAT_VERSION = "1"

SCHEMA = """
-- Megaprojekto duomenų eksportas.
-- Failų stulpeliai (*_file) rodo kelią failų ZIP archyve.

CREATE TABLE export_info (
    key   TEXT PRIMARY KEY,
    value TEXT
);

-- ===== Daiktų inventorizacija =====
CREATE TABLE locations (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT
);

CREATE TABLE items (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    description    TEXT,
    location_id    INTEGER REFERENCES locations(id),  -- vieta
    parent_id      INTEGER REFERENCES items(id),      -- daiktas, kuriame šis yra
    photo_file     TEXT,                              -- nuotrauka (kelias ZIP'e)
    thumbnail_file TEXT,                              -- miniatiūra (kelias ZIP'e)
    created_at     TEXT,
    updated_at     TEXT
);

-- ===== Muzikos grupės =====
CREATE TABLE bands (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    description TEXT,
    created_at  TEXT
);

CREATE TABLE songs (
    id               INTEGER PRIMARY KEY,
    band_id          INTEGER NOT NULL REFERENCES bands(id),
    title            TEXT NOT NULL,
    duration_seconds INTEGER,      -- trukmė sekundėmis
    duration         TEXT,         -- ta pati trukmė, m:ss (tik skaitymui)
    starts_with      TEXT,         -- drums / guitar / bass / synth / vocals / all / other
    starts_with_name TEXT,         -- žmogui suprantamas pavadinimas (tik skaitymui)
    audio_file       TEXT,         -- garso failas (kelias ZIP'e)
    lyrics           TEXT
);

CREATE TABLE albums (
    id          INTEGER PRIMARY KEY,
    band_id     INTEGER NOT NULL REFERENCES bands(id),
    title       TEXT NOT NULL,
    year        INTEGER,
    description TEXT
);

CREATE TABLE album_tracks (
    id       INTEGER PRIMARY KEY,
    album_id INTEGER NOT NULL REFERENCES albums(id),
    song_id  INTEGER NOT NULL REFERENCES songs(id),
    position INTEGER NOT NULL     -- eilės numeris albume
);

CREATE TABLE setlists (
    id        INTEGER PRIMARY KEY,
    band_id   INTEGER NOT NULL REFERENCES bands(id),
    name      TEXT NOT NULL,
    kind      TEXT,               -- concert / album / other
    kind_name TEXT,               -- žmogui suprantamas tipas (tik skaitymui)
    date      TEXT,               -- YYYY-MM-DD
    venue     TEXT,
    album_id  INTEGER REFERENCES albums(id),
    notes     TEXT
);

CREATE TABLE setlist_songs (
    id         INTEGER PRIMARY KEY,
    setlist_id INTEGER NOT NULL REFERENCES setlists(id),
    song_id    INTEGER NOT NULL REFERENCES songs(id),
    position   INTEGER NOT NULL   -- eilės numeris setliste
);

-- ===== Pasakotojas =====
CREATE TABLE stories (
    id         INTEGER PRIMARY KEY,
    title      TEXT NOT NULL,
    notes      TEXT,
    position   INTEGER,
    created_at TEXT
);

CREATE TABLE listeners (
    id       INTEGER PRIMARY KEY,
    name     TEXT NOT NULL,       -- žmogus, kuriam pasakojama
    notes    TEXT,
    position INTEGER
);

CREATE TABLE tellings (
    id          INTEGER PRIMARY KEY,
    story_id    INTEGER NOT NULL REFERENCES stories(id),
    listener_id INTEGER NOT NULL REFERENCES listeners(id),
    told_on     TEXT,             -- YYYY-MM-DD, kada papasakota
    note        TEXT
);

-- ===== Patogios peržiūros (VIEW) DB Browser'iui =====
CREATE VIEW items_overview AS
SELECT i.id, i.name, i.description,
       l.name AS location, p.name AS inside_item, i.photo_file
FROM items i
LEFT JOIN locations l ON l.id = i.location_id
LEFT JOIN items p     ON p.id = i.parent_id
ORDER BY i.name;

CREATE VIEW setlists_overview AS
SELECT b.name AS band, s.name AS setlist, s.kind_name, s.date, s.venue,
       ss.position, so.title AS song, so.duration, so.starts_with_name
FROM setlist_songs ss
JOIN setlists s ON s.id = ss.setlist_id
JOIN bands b    ON b.id = s.band_id
JOIN songs so   ON so.id = ss.song_id
ORDER BY b.name, s.date, s.name, ss.position;

CREATE VIEW albums_overview AS
SELECT b.name AS band, a.title AS album, a.year,
       t.position, so.title AS song, so.duration
FROM album_tracks t
JOIN albums a ON a.id = t.album_id
JOIN bands b  ON b.id = a.band_id
JOIN songs so ON so.id = t.song_id
ORDER BY b.name, a.year, a.title, t.position;

CREATE VIEW tellings_overview AS
SELECT s.title AS story, l.name AS listener, t.told_on, t.note
FROM tellings t
JOIN stories s   ON s.id = t.story_id
JOIN listeners l ON l.id = t.listener_id
ORDER BY s.position, s.id, l.position, l.id;
"""


def _mmss(seconds):
    if not seconds:
        return None
    h, rest = divmod(int(seconds), 3600)
    m, s = divmod(rest, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m}:{s:02d}"


def _dt(value):
    return value.isoformat() if value else None


def _f(field):
    return field.name or None


def user_files(user):
    """Visi vartotojo failai (saugyklos keliai), kurie eksportuojami į ZIP."""
    names = []
    for item in Item.objects.filter(user=user):
        names += [n for n in (item.photo.name, item.thumbnail.name) if n]
    for song in Song.objects.filter(band__owner=user):
        if song.audio.name:
            names.append(song.audio.name)
    return [n for n in names if default_storage.exists(n)]


def summary(user):
    files = user_files(user)
    return {
        "locations": Location.objects.filter(user=user).count(),
        "items": Item.objects.filter(user=user).count(),
        "bands": Band.objects.filter(owner=user).count(),
        "songs": Song.objects.filter(band__owner=user).count(),
        "albums": sum(b.albums.count() for b in Band.objects.filter(owner=user)),
        "setlists": sum(b.setlists.count() for b in Band.objects.filter(owner=user)),
        "stories": Story.objects.filter(user=user).count(),
        "listeners": Listener.objects.filter(user=user).count(),
        "tellings": Telling.objects.filter(story__user=user).count(),
        "file_count": len(files),
        "file_bytes": sum(default_storage.size(n) for n in files),
    }


def build_sqlite(user, path):
    conn = sqlite3.connect(path)
    try:
        conn.executescript(SCHEMA)
        cur = conn.cursor()
        cur.executemany(
            "INSERT INTO export_info VALUES (?, ?)",
            [
                ("format", FORMAT_NAME),
                ("version", FORMAT_VERSION),
                ("exported_at", timezone.localtime().isoformat(timespec="seconds")),
                ("username", user.get_username()),
                ("files_note", "Nuotraukos ir garso failai – atskirame ZIP faile; keliai nurodyti *_file stulpeliuose."),
            ],
        )

        # Inventorius
        cur.executemany(
            "INSERT INTO locations VALUES (?, ?, ?)",
            [(l.pk, l.name, l.description) for l in Location.objects.filter(user=user)],
        )
        cur.executemany(
            "INSERT INTO items VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (i.pk, i.name, i.description, i.location_id, i.parent_id,
                 _f(i.photo), _f(i.thumbnail), _dt(i.created_at), _dt(i.updated_at))
                for i in Item.objects.filter(user=user)
            ],
        )

        # Grupės
        bands = Band.objects.filter(owner=user)
        cur.executemany(
            "INSERT INTO bands VALUES (?, ?, ?, ?)",
            [(b.pk, b.name, b.description, _dt(b.created_at)) for b in bands],
        )
        songs = Song.objects.filter(band__in=bands)
        cur.executemany(
            "INSERT INTO songs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (s.pk, s.band_id, s.title, s.duration, _mmss(s.duration), s.starts_with or None,
                 s.get_starts_with_display() if s.starts_with else None, _f(s.audio), s.lyrics)
                for s in songs
            ],
        )
        albums = [a for b in bands for a in b.albums.all()]
        cur.executemany(
            "INSERT INTO albums VALUES (?, ?, ?, ?, ?)",
            [(a.pk, a.band_id, a.title, a.year, a.description) for a in albums],
        )
        cur.executemany(
            "INSERT INTO album_tracks VALUES (?, ?, ?, ?)",
            [(t.pk, t.album_id, t.song_id, t.position)
             for t in AlbumTrack.objects.filter(album__band__in=bands)],
        )
        setlists = [s for b in bands for s in b.setlists.all()]
        cur.executemany(
            "INSERT INTO setlists VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [
                (s.pk, s.band_id, s.name, s.kind, s.get_kind_display(),
                 s.date.isoformat() if s.date else None, s.venue, s.album_id, s.notes)
                for s in setlists
            ],
        )
        cur.executemany(
            "INSERT INTO setlist_songs VALUES (?, ?, ?, ?)",
            [(e.pk, e.setlist_id, e.song_id, e.position)
             for e in SetlistSong.objects.filter(setlist__band__in=bands)],
        )

        # Pasakotojas
        cur.executemany(
            "INSERT INTO stories VALUES (?, ?, ?, ?, ?)",
            [(s.pk, s.title, s.notes, s.position, _dt(s.created_at))
             for s in Story.objects.filter(user=user)],
        )
        cur.executemany(
            "INSERT INTO listeners VALUES (?, ?, ?, ?)",
            [(l.pk, l.name, l.notes, l.position) for l in Listener.objects.filter(user=user)],
        )
        cur.executemany(
            "INSERT INTO tellings VALUES (?, ?, ?, ?, ?)",
            [(t.pk, t.story_id, t.listener_id, t.told_on.isoformat() if t.told_on else None, t.note)
             for t in Telling.objects.filter(story__user=user)],
        )
        conn.commit()
    finally:
        conn.close()


def build_zip(user, fileobj):
    """Supakuoja visus vartotojo failus. Vidiniai keliai = keliai iš *_file stulpelių."""
    # ZIP_STORED: nuotraukos ir audio jau suspausti, o WAV glaudinimas daug laiko, mažai naudos
    with zipfile.ZipFile(fileobj, "w", compression=zipfile.ZIP_STORED, allowZip64=True) as zf:
        for name in user_files(user):
            with default_storage.open(name, "rb") as src, zf.open(name, "w", force_zip64=True) as dst:
                for chunk in iter(lambda: src.read(1024 * 1024), b""):
                    dst.write(chunk)
