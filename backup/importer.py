"""Duomenų importas iš eksportuoto SQLite failo (+ nebūtinas failų ZIP)."""
import posixpath
import sqlite3
import zipfile
from datetime import date

from django.core.files import File
from django.core.files.storage import default_storage
from django.db import transaction

from bands.forms import parse_duration
from bands.models import Album, AlbumTrack, Band, Setlist, SetlistSong, Song
from inventory.models import Item, Location
from storyteller.models import Listener, Story, Telling

from .exporter import FORMAT_NAME


# didesnių ID neperimam – sugadintas failas galėtų išnaudoti visą SQLite numeraciją
MAX_KEPT_ID = 1_000_000_000


class ImportError_(Exception):
    """Klaida, kurią rodome vartotojui."""


def _text(value, max_len=None):
    value = "" if value is None else str(value)
    return value[:max_len] if max_len else value


def _int(value):
    try:
        return int(value) if value not in (None, "") else None
    except (TypeError, ValueError):
        return None


def _date(value):
    try:
        return date.fromisoformat(str(value)[:10]) if value else None
    except ValueError:
        return None


class Importer:
    def __init__(self, user, db_path, zip_file=None, replace=False):
        self.user = user
        self.db_path = db_path
        self.zip = None
        self.zip_names = set()
        if zip_file:
            try:
                self.zip = zipfile.ZipFile(zip_file)
            except zipfile.BadZipFile:
                raise ImportError_("Failų archyvas nėra tinkamas ZIP failas.")
            self.zip_names = set(self.zip.namelist())
        self.replace = replace
        self.stats = {k: 0 for k in (
            "locations", "items", "bands", "songs", "albums", "album_tracks",
            "setlists", "setlist_songs", "stories", "listeners", "tellings", "files",
        )}
        self.missing_files = []
        self.renamed_bands = []
        self.changed_item_ids = 0  # kiek daiktų gavo naują ID (senas buvo užimtas)
        self._saved_files = []  # jei importas nepavyks – ištrinsim

    # ---------- skaitymas ----------

    def _open(self):
        try:
            conn = sqlite3.connect(f"file:{self.db_path}?mode=ro", uri=True)
            conn.row_factory = sqlite3.Row
            tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        except sqlite3.DatabaseError:
            raise ImportError_("Failas nėra SQLite duomenų bazė.")
        if "export_info" not in tables:
            conn.close()
            raise ImportError_("Šis SQLite failas nėra Megaprojekto eksportas (nėra lentelės export_info).")
        info = dict(conn.execute("SELECT key, value FROM export_info").fetchall())
        if info.get("format") != FORMAT_NAME:
            conn.close()
            raise ImportError_("Netinkamas eksporto formatas.")
        self.tables = tables
        return conn

    def _rows(self, conn, table, order="id"):
        if table not in self.tables:
            return []
        return conn.execute(f"SELECT * FROM {table} ORDER BY {order}").fetchall()

    def _keep_ids(self, model, rows):
        """Kuriuos ID iš failo galima palikti originalius (dar niekieno neužimti).

        Grąžina (eilutės, laisvi ID). Eilutės su paliekamais ID eina pirmos, kad
        naujai sugeneruotas ID neužimtų numerio, kurio reikės vėlesnei eilutei.
        """
        taken = set(model.objects.values_list("pk", flat=True))
        free = {
            r["id"] for r in rows
            if isinstance(r["id"], int) and 0 < r["id"] <= MAX_KEPT_ID and r["id"] not in taken
        }
        return sorted(rows, key=lambda r: r["id"] not in free), free

    # ---------- failai ----------

    def _attach(self, field, path):
        """Įrašo failą iš ZIP į saugyklą (nauju vardu). Grąžina True, jei pavyko."""
        if not path:
            return False
        path = str(path).replace("\\", "/")
        if path not in self.zip_names:
            self.missing_files.append(path)
            return False
        with self.zip.open(path) as src:
            field.save(posixpath.basename(path), File(src), save=False)
        self._saved_files.append(field.name)
        self.stats["files"] += 1
        return True

    # ---------- pagrindinis ----------

    def run(self):
        conn = self._open()
        try:
            with transaction.atomic():
                if self.replace:
                    self._delete_existing()
                self._import_inventory(conn)
                self._import_bands(conn)
                self._import_storyteller(conn)
        except Exception:
            for name in self._saved_files:  # atšaukiam įrašytus failus
                if default_storage.exists(name):
                    default_storage.delete(name)
            raise
        finally:
            conn.close()
            if self.zip:
                self.zip.close()
        return self

    def _delete_existing(self):
        old_files = []
        for item in Item.objects.filter(user=self.user):
            old_files += [item.photo.name, item.thumbnail.name]
        Item.objects.filter(user=self.user).delete()
        Location.objects.filter(user=self.user).delete()
        # dainų garso failus ištrins post_delete signalas (po sėkmingo commit)
        Band.objects.filter(owner=self.user).delete()
        Story.objects.filter(user=self.user).delete()  # kartu su žymomis (tellings)
        Listener.objects.filter(user=self.user).delete()

        def cleanup():
            for name in old_files:
                if name and default_storage.exists(name):
                    default_storage.delete(name)

        transaction.on_commit(cleanup)

    def _import_inventory(self, conn):
        loc_map = {}
        existing = {l.name.lower(): l for l in Location.objects.filter(user=self.user)}
        rows, free_ids = self._keep_ids(Location, self._rows(conn, "locations"))
        for r in rows:
            name = _text(r["name"], 100).strip()
            if not name:
                continue
            loc = existing.get(name.lower())
            if loc is None:  # tos pačios vietos nedubliuojam
                loc = Location.objects.create(
                    pk=r["id"] if r["id"] in free_ids else None,
                    user=self.user, name=name, description=_text(r["description"]),
                )
                existing[name.lower()] = loc
                self.stats["locations"] += 1
            loc_map[r["id"]] = loc

        item_map, parents = {}, {}
        rows, free_ids = self._keep_ids(Item, self._rows(conn, "items"))
        for r in rows:
            item = Item(
                pk=r["id"] if r["id"] in free_ids else None,  # ID užrašytas ant lipdukų
                user=self.user,
                name=_text(r["name"], 200) or "Be pavadinimo",
                description=_text(r["description"]),
                location=loc_map.get(r["location_id"]),
            )
            if self.zip:
                if self._attach(item.photo, r["photo_file"]):
                    self._attach(item.thumbnail, r["thumbnail_file"])
            elif r["photo_file"]:
                self.missing_files.append(r["photo_file"])
            item.save(force_insert=True)  # niekada neperrašom esamo daikto
            if item.pk != r["id"]:
                self.changed_item_ids += 1
            item_map[r["id"]] = item
            if r["parent_id"] is not None:
                parents[item.pk] = r["parent_id"]
            self.stats["items"] += 1

        for pk, old_parent in parents.items():  # antras praėjimas – tėviniai daiktai
            parent = item_map.get(old_parent)
            if parent and parent.pk != pk:
                Item.objects.filter(pk=pk).update(parent=parent)

    def _unique_band_name(self, name):
        taken = {n.lower() for n in Band.objects.filter(owner=self.user).values_list("name", flat=True)}
        if name.lower() not in taken:
            return name
        i = 2
        while f"{name} ({i})".lower() in taken:
            i += 1
        return f"{name} ({i})"

    def _import_bands(self, conn):
        band_map = {}
        for r in self._rows(conn, "bands"):
            original = _text(r["name"], 90).strip() or "Grupė"
            name = self._unique_band_name(original)
            if name != original:
                self.renamed_bands.append((original, name))
            band_map[r["id"]] = Band.objects.create(
                owner=self.user, name=name, description=_text(r["description"])
            )
            self.stats["bands"] += 1

        starters = dict(Song.STARTERS)
        song_map = {}
        for r in self._rows(conn, "songs"):
            band = band_map.get(r["band_id"])
            if not band:
                continue
            duration = _int(r["duration_seconds"])
            if duration is None and r["duration"]:
                try:
                    duration = parse_duration(r["duration"])
                except Exception:
                    duration = None
            song = Song(
                band=band,
                title=_text(r["title"], 200) or "Be pavadinimo",
                duration=duration,
                starts_with=r["starts_with"] if r["starts_with"] in starters else "",
                lyrics=_text(r["lyrics"]),
            )
            if self.zip:
                self._attach(song.audio, r["audio_file"])
            elif r["audio_file"]:
                self.missing_files.append(r["audio_file"])
            song.save()
            song_map[r["id"]] = song
            self.stats["songs"] += 1

        album_map = {}
        for r in self._rows(conn, "albums"):
            band = band_map.get(r["band_id"])
            if not band:
                continue
            album_map[r["id"]] = Album.objects.create(
                band=band,
                title=_text(r["title"], 200) or "Be pavadinimo",
                year=_int(r["year"]),
                description=_text(r["description"]),
            )
            self.stats["albums"] += 1

        seen = set()
        for r in self._rows(conn, "album_tracks", order="album_id, position, id"):
            album, song = album_map.get(r["album_id"]), song_map.get(r["song_id"])
            if album and song and song.band_id == album.band_id and (album.pk, song.pk) not in seen:
                AlbumTrack.objects.create(album=album, song=song, position=_int(r["position"]) or 0)
                seen.add((album.pk, song.pk))
                self.stats["album_tracks"] += 1

        kinds = dict(Setlist.KINDS)
        setlist_map = {}
        for r in self._rows(conn, "setlists"):
            band = band_map.get(r["band_id"])
            if not band:
                continue
            album = album_map.get(r["album_id"])
            setlist_map[r["id"]] = Setlist.objects.create(
                band=band,
                name=_text(r["name"], 200) or "Setlistas",
                kind=r["kind"] if r["kind"] in kinds else Setlist.KIND_OTHER,
                date=_date(r["date"]),
                venue=_text(r["venue"], 200),
                album=album if album and album.band_id == band.pk else None,
                notes=_text(r["notes"]),
            )
            self.stats["setlists"] += 1

        seen = set()
        for r in self._rows(conn, "setlist_songs", order="setlist_id, position, id"):
            setlist, song = setlist_map.get(r["setlist_id"]), song_map.get(r["song_id"])
            if setlist and song and song.band_id == setlist.band_id and (setlist.pk, song.pk) not in seen:
                SetlistSong.objects.create(setlist=setlist, song=song, position=_int(r["position"]) or 0)
                seen.add((setlist.pk, song.pk))
                self.stats["setlist_songs"] += 1

    def _import_storyteller(self, conn):
        # žmonės – kaip vietos: to paties vardo nedubliuojam (vardas unikalus)
        listener_map = {}
        existing = {l.name.lower(): l for l in Listener.objects.filter(user=self.user)}
        for r in self._rows(conn, "listeners", order="position, id"):
            name = _text(r["name"], 100).strip()
            if not name:
                continue
            listener = existing.get(name.lower())
            if listener is None:
                listener = Listener.objects.create(
                    user=self.user, name=name, notes=_text(r["notes"]),
                    position=_int(r["position"]) or 0,
                )
                existing[name.lower()] = listener
                self.stats["listeners"] += 1
            listener_map[r["id"]] = listener

        story_map = {}
        for r in self._rows(conn, "stories", order="position, id"):
            story_map[r["id"]] = Story.objects.create(
                user=self.user,
                title=_text(r["title"], 200).strip() or "Be pavadinimo",
                notes=_text(r["notes"]),
                position=_int(r["position"]) or 0,
            )
            self.stats["stories"] += 1

        seen = set()
        for r in self._rows(conn, "tellings"):
            story, listener = story_map.get(r["story_id"]), listener_map.get(r["listener_id"])
            if story and listener and (story.pk, listener.pk) not in seen:
                telling = Telling(story=story, listener=listener, note=_text(r["note"]))
                told_on = _date(r["told_on"])
                if told_on:
                    telling.told_on = told_on
                telling.save()
                seen.add((story.pk, listener.pk))
                self.stats["tellings"] += 1
