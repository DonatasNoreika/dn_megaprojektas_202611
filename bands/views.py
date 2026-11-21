from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.core.files.storage import default_storage
from django.db.models import Count, Max, Sum
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import view_mode
from core.decorators import module_required

from .forms import AlbumForm, BandForm, BandMemberForm, SetlistForm, SongForm
from .models import Album, AlbumTrack, Band, BandMember, Setlist, SetlistSong, Song

MODULE = "bands"


# ---------- pagalbinės ----------

def _is_htmx(request):
    return request.headers.get("HX-Request") and not request.headers.get(
        "HX-History-Restore-Request"
    )


def _redirect(request, url):
    """htmx užklausai – HX-Redirect, kitaip – įprastas redirect."""
    if _is_htmx(request):
        response = HttpResponse(status=204)
        response["HX-Redirect"] = url
        return response
    return redirect(url)


def _band(request, band_id, edit=False):
    """Grupė, kurią vartotojas gali matyti (savo arba kurioje yra narys).

    edit=True – tik grupės administratoriui (kūrėjui); nariui – 403.
    band.can_edit naudojamas šablonuose redagavimo mygtukams rodyti.
    """
    band = get_object_or_404(Band.visible_to(request.user), pk=band_id)
    band.can_edit = band.owner_id == request.user.pk
    if edit and not band.can_edit:
        raise PermissionDenied("Grupę redaguoti gali tik jos administratorius.")
    return band


def _ctx(request, band, tab, **extra):
    ctx = {
        "band": band,
        "tab": tab,
        "all_bands": Band.visible_to(request.user),
    }
    ctx.update(extra)
    return ctx


def _form_page(request, band, tab, form, title, cancel_url, multipart=False):
    return render(
        request,
        "bands/form_page.html",
        _ctx(request, band, tab, form=form, form_title=title, cancel_url=cancel_url, multipart=multipart),
    )


# ---------- grupės ----------

@module_required(MODULE)
def index(request):
    bands = Band.objects.filter(owner=request.user).annotate(
        song_count=Count("songs", distinct=True),
        setlist_count=Count("setlists", distinct=True),
    )
    form = BandForm(owner=request.user)
    if request.method == "POST":
        form = BandForm(request.POST, owner=request.user)
        if form.is_valid():
            band = form.save(commit=False)
            band.owner = request.user
            band.save()
            messages.success(request, f"Grupė „{band.name}“ sukurta.")
            return redirect("bands:setlist_list", band_id=band.pk)
    member_bands = Band.objects.filter(members__user=request.user).select_related("owner").annotate(
        song_count=Count("songs", distinct=True),
        setlist_count=Count("setlists", distinct=True),
    )
    return render(
        request,
        "bands/index.html",
        {
            "bands": bands,
            "member_bands": member_bands,
            "form": form,
            "display": view_mode(request, "bands"),
            "view_modes": [("grid", "Blokeliai", "view-grid"), ("list", "Sąrašas", "view-list")],
        },
    )


@module_required(MODULE)
def band_detail(request, band_id):
    return redirect("bands:setlist_list", band_id=_band(request, band_id).pk)


@module_required(MODULE)
def band_edit(request, band_id):
    band = _band(request, band_id, edit=True)
    form = BandForm(request.POST or None, instance=band, owner=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Grupės duomenys išsaugoti.")
        return redirect("bands:setlist_list", band_id=band.pk)
    return _form_page(
        request, band, "", form, "Redaguoti grupę", reverse("bands:setlist_list", args=[band.pk])
    )


@module_required(MODULE)
@require_POST
def band_delete(request, band_id):
    band = _band(request, band_id, edit=True)
    name = band.name
    band.delete()
    messages.success(request, f"Grupė „{name}“ ištrinta.")
    return _redirect(request, reverse("bands:index"))


# ---------- setlistai ----------

@module_required(MODULE)
def setlist_list(request, band_id):
    band = _band(request, band_id)
    today = timezone.localdate()
    setlists = list(
        band.setlists.select_related("album").annotate(
            song_count=Count("entries"), total=Sum("entries__song__duration")
        )
    )
    upcoming = sorted(
        (s for s in setlists if s.kind == Setlist.KIND_CONCERT and s.date and s.date >= today),
        key=lambda s: s.date,
    )
    past = sorted(
        (s for s in setlists if s.kind == Setlist.KIND_CONCERT and s.date and s.date < today),
        key=lambda s: s.date,
        reverse=True,
    )
    albums = [s for s in setlists if s.kind == Setlist.KIND_ALBUM]
    taken = {s.pk for s in upcoming + past + albums}
    other = [s for s in setlists if s.pk not in taken]

    groups = [
        ("mic", "Artimiausi koncertai", upcoming[1:]),
        ("disc", "Albumai", albums),
        ("setlist", "Kiti", other),
        ("history", "Praėję koncertai", past),
    ]
    return render(
        request,
        "bands/setlist_list.html",
        _ctx(
            request,
            band,
            "setlists",
            next_concert=upcoming[0] if upcoming else None,
            groups=[(i, t, items) for i, t, items in groups if items],
        ),
    )


def _setlist_songs_ctx(band, setlist):
    entries = list(setlist.entries.select_related("song"))
    in_list = {e.song_id for e in entries}
    durations = [e.song.duration for e in entries]
    return {
        "band": band,
        "setlist": setlist,
        "entries": entries,
        "available_songs": band.songs.exclude(pk__in=in_list),
        "total_seconds": sum(d for d in durations if d),
        "missing_durations": sum(1 for d in durations if not d),
    }


def _render_setlist_songs(request, band, setlist):
    return render(request, "bands/partials/setlist_songs.html", _setlist_songs_ctx(band, setlist))


@module_required(MODULE)
def setlist_detail(request, band_id, pk):
    band = _band(request, band_id)
    setlist = get_object_or_404(Setlist.objects.select_related("album"), pk=pk, band=band)
    ctx = _ctx(request, band, "setlists")
    ctx.update(_setlist_songs_ctx(band, setlist))
    return render(request, "bands/setlist_detail.html", ctx)


@module_required(MODULE)
def setlist_create(request, band_id):
    band = _band(request, band_id, edit=True)
    if request.method == "POST":
        form = SetlistForm(request.POST, band=band)
        if form.is_valid():
            setlist = form.save(commit=False)
            setlist.band = band
            setlist.save()
            return redirect("bands:setlist_detail", band_id=band.pk, pk=setlist.pk)
    else:
        initial = {}
        if request.GET.get("kind") in dict(Setlist.KINDS):
            initial["kind"] = request.GET["kind"]
        album_id = request.GET.get("album", "")
        if album_id.isdigit():
            album = band.albums.filter(pk=album_id).first()
            if album:
                initial.update(album=album, kind=Setlist.KIND_ALBUM, name=album.title)
        form = SetlistForm(band=band, initial=initial)
    return _form_page(
        request, band, "setlists", form, "Naujas setlistas", reverse("bands:setlist_list", args=[band.pk])
    )


@module_required(MODULE)
def setlist_edit(request, band_id, pk):
    band = _band(request, band_id, edit=True)
    setlist = get_object_or_404(Setlist, pk=pk, band=band)
    form = SetlistForm(request.POST or None, instance=setlist, band=band)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("bands:setlist_detail", band_id=band.pk, pk=setlist.pk)
    return _form_page(
        request,
        band,
        "setlists",
        form,
        f"Redaguoti „{setlist.name}“",
        reverse("bands:setlist_detail", args=[band.pk, setlist.pk]),
    )


@module_required(MODULE)
@require_POST
def setlist_delete(request, band_id, pk):
    band = _band(request, band_id, edit=True)
    setlist = get_object_or_404(Setlist, pk=pk, band=band)
    name = setlist.name
    setlist.delete()
    messages.success(request, f"Setlistas „{name}“ ištrintas.")
    return _redirect(request, reverse("bands:setlist_list", args=[band.pk]))


@module_required(MODULE)
@require_POST
def setlist_add_song(request, band_id, pk):
    band = _band(request, band_id, edit=True)
    setlist = get_object_or_404(Setlist, pk=pk, band=band)
    song_id = request.POST.get("song", "")
    if song_id.isdigit():
        song = band.songs.filter(pk=song_id).first()
        if song and not setlist.entries.filter(song=song).exists():
            last = setlist.entries.aggregate(m=Max("position"))["m"] or 0
            SetlistSong.objects.create(setlist=setlist, song=song, position=last + 1)
    if _is_htmx(request):
        return _render_setlist_songs(request, band, setlist)
    return redirect("bands:setlist_detail", band_id=band.pk, pk=setlist.pk)


@module_required(MODULE)
@require_POST
def setlist_remove_song(request, band_id, pk, entry_id):
    band = _band(request, band_id, edit=True)
    setlist = get_object_or_404(Setlist, pk=pk, band=band)
    setlist.entries.filter(pk=entry_id).delete()
    if _is_htmx(request):
        return _render_setlist_songs(request, band, setlist)
    return redirect("bands:setlist_detail", band_id=band.pk, pk=setlist.pk)


@module_required(MODULE)
@require_POST
def setlist_reorder(request, band_id, pk):
    band = _band(request, band_id, edit=True)
    setlist = get_object_or_404(Setlist, pk=pk, band=band)
    ids = [int(x) for x in request.POST.getlist("order") if x.isdigit()]
    entries = {e.pk: e for e in setlist.entries.filter(pk__in=ids)}
    to_update = []
    for index, entry_id in enumerate(ids, start=1):
        entry = entries.get(entry_id)
        if entry:
            entry.position = index
            to_update.append(entry)
    SetlistSong.objects.bulk_update(to_update, ["position"])
    return HttpResponse(status=204)


# ---------- dainos ----------

@module_required(MODULE)
def song_list(request, band_id):
    band = _band(request, band_id)
    q = request.GET.get("q", "").strip()
    songs = band.songs.annotate(setlist_count=Count("setlist_entries"))
    if q:
        songs = songs.filter(search_index__contains=q.lower())
    ctx = _ctx(request, band, "songs", songs=songs, q=q)
    if _is_htmx(request):
        return render(request, "bands/partials/song_table.html", ctx)
    return render(request, "bands/song_list.html", ctx)


@module_required(MODULE)
def song_detail(request, band_id, pk):
    band = _band(request, band_id)
    song = get_object_or_404(Song, pk=pk, band=band)
    setlists = song.setlists.order_by("-date", "name")
    albums = song.albums.all()
    return render(
        request,
        "bands/song_detail.html",
        _ctx(request, band, "songs", song=song, setlists=setlists, albums=albums),
    )


@module_required(MODULE)
def song_lyrics(request, band_id, pk):
    """Teksto langas (modal) setliste."""
    band = _band(request, band_id)
    song = get_object_or_404(Song, pk=pk, band=band)
    return render(request, "bands/partials/lyrics_modal.html", {"song": song, "band": band})


def _save_song(request, form, band, old_audio=""):
    song = form.save(commit=False)
    song.band = band
    if form.cleaned_data.get("remove_audio") and "audio" not in request.FILES:
        song.audio = ""
    song.save()
    if old_audio and old_audio != song.audio.name and default_storage.exists(old_audio):
        default_storage.delete(old_audio)
    return song


@module_required(MODULE)
def song_create(request, band_id):
    band = _band(request, band_id, edit=True)
    setlist = album = None
    setlist_id = request.GET.get("setlist", "")
    if setlist_id.isdigit():
        setlist = band.setlists.filter(pk=setlist_id).first()
    album_id = request.GET.get("album", "")
    if album_id.isdigit():
        album = band.albums.filter(pk=album_id).first()

    if request.method == "POST":
        form = SongForm(request.POST, request.FILES)
        if form.is_valid():
            song = _save_song(request, form, band)
            messages.success(request, f"Daina „{song.title}“ pridėta.")
            if setlist:  # sukurta iš setlisto – iškart įdedam į jį
                last = setlist.entries.aggregate(m=Max("position"))["m"] or 0
                SetlistSong.objects.create(setlist=setlist, song=song, position=last + 1)
                return redirect("bands:setlist_detail", band_id=band.pk, pk=setlist.pk)
            if album:  # sukurta iš albumo – iškart įdedam į jį
                last = album.tracks.aggregate(m=Max("position"))["m"] or 0
                AlbumTrack.objects.create(album=album, song=song, position=last + 1)
                return redirect("bands:album_detail", band_id=band.pk, pk=album.pk)
            return redirect("bands:song_detail", band_id=band.pk, pk=song.pk)
    else:
        form = SongForm()

    if setlist:
        cancel = reverse("bands:setlist_detail", args=[band.pk, setlist.pk])
    elif album:
        cancel = reverse("bands:album_detail", args=[band.pk, album.pk])
    else:
        cancel = reverse("bands:song_list", args=[band.pk])
    return render(
        request,
        "bands/song_form.html",
        _ctx(request, band, "songs", form=form, cancel_url=cancel, setlist=setlist, album=album),
    )


@module_required(MODULE)
def song_edit(request, band_id, pk):
    band = _band(request, band_id, edit=True)
    song = get_object_or_404(Song, pk=pk, band=band)
    if request.method == "POST":
        old_audio = song.audio.name
        form = SongForm(request.POST, request.FILES, instance=song)
        if form.is_valid():
            _save_song(request, form, band, old_audio=old_audio)
            messages.success(request, "Daina išsaugota.")
            return redirect("bands:song_detail", band_id=band.pk, pk=song.pk)
    else:
        form = SongForm(instance=song)
    return render(
        request,
        "bands/song_form.html",
        _ctx(
            request,
            band,
            "songs",
            form=form,
            song=song,
            cancel_url=reverse("bands:song_detail", args=[band.pk, song.pk]),
        ),
    )


@module_required(MODULE)
@require_POST
def song_delete(request, band_id, pk):
    band = _band(request, band_id, edit=True)
    song = get_object_or_404(Song, pk=pk, band=band)
    title = song.title
    song.delete()  # garso failą ištrina post_delete signalas
    messages.success(request, f"Daina „{title}“ ištrinta.")
    return _redirect(request, reverse("bands:song_list", args=[band.pk]))


# ---------- albumai ----------

@module_required(MODULE)
def album_list(request, band_id):
    band = _band(request, band_id)
    albums = band.albums.annotate(track_count=Count("tracks"), total=Sum("tracks__song__duration"))
    return render(request, "bands/album_list.html", _ctx(request, band, "albums", albums=albums))


def _album_tracks_ctx(band, album):
    tracks = list(album.tracks.select_related("song"))
    in_album = {t.song_id for t in tracks}
    durations = [t.song.duration for t in tracks]
    return {
        "band": band,
        "album": album,
        "tracks": tracks,
        "available_songs": band.songs.exclude(pk__in=in_album),
        "total_seconds": sum(d for d in durations if d),
        "missing_durations": sum(1 for d in durations if not d),
    }


@module_required(MODULE)
def album_detail(request, band_id, pk):
    band = _band(request, band_id)
    album = get_object_or_404(Album, pk=pk, band=band)
    ctx = _ctx(request, band, "albums", setlists=album.setlists.all())
    ctx.update(_album_tracks_ctx(band, album))
    return render(request, "bands/album_detail.html", ctx)


@module_required(MODULE)
@require_POST
def album_add_song(request, band_id, pk):
    band = _band(request, band_id, edit=True)
    album = get_object_or_404(Album, pk=pk, band=band)
    song_id = request.POST.get("song", "")
    if song_id.isdigit():
        song = band.songs.filter(pk=song_id).first()
        if song and not album.tracks.filter(song=song).exists():
            last = album.tracks.aggregate(m=Max("position"))["m"] or 0
            AlbumTrack.objects.create(album=album, song=song, position=last + 1)
    if _is_htmx(request):
        return render(request, "bands/partials/album_tracks.html", _album_tracks_ctx(band, album))
    return redirect("bands:album_detail", band_id=band.pk, pk=album.pk)


@module_required(MODULE)
@require_POST
def album_remove_song(request, band_id, pk, track_id):
    band = _band(request, band_id, edit=True)
    album = get_object_or_404(Album, pk=pk, band=band)
    album.tracks.filter(pk=track_id).delete()
    if _is_htmx(request):
        return render(request, "bands/partials/album_tracks.html", _album_tracks_ctx(band, album))
    return redirect("bands:album_detail", band_id=band.pk, pk=album.pk)


@module_required(MODULE)
@require_POST
def album_reorder(request, band_id, pk):
    band = _band(request, band_id, edit=True)
    album = get_object_or_404(Album, pk=pk, band=band)
    ids = [int(x) for x in request.POST.getlist("order") if x.isdigit()]
    tracks = {t.pk: t for t in album.tracks.filter(pk__in=ids)}
    to_update = []
    for index, track_id in enumerate(ids, start=1):
        track = tracks.get(track_id)
        if track:
            track.position = index
            to_update.append(track)
    AlbumTrack.objects.bulk_update(to_update, ["position"])
    return HttpResponse(status=204)


@module_required(MODULE)
def album_create(request, band_id):
    band = _band(request, band_id, edit=True)
    form = AlbumForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        album = form.save(commit=False)
        album.band = band
        album.save()
        return redirect("bands:album_detail", band_id=band.pk, pk=album.pk)
    return _form_page(
        request, band, "albums", form, "Naujas albumas", reverse("bands:album_list", args=[band.pk])
    )


@module_required(MODULE)
def album_edit(request, band_id, pk):
    band = _band(request, band_id, edit=True)
    album = get_object_or_404(Album, pk=pk, band=band)
    form = AlbumForm(request.POST or None, instance=album)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("bands:album_detail", band_id=band.pk, pk=album.pk)
    return _form_page(
        request,
        band,
        "albums",
        form,
        f"Redaguoti „{album.title}“",
        reverse("bands:album_detail", args=[band.pk, album.pk]),
    )


@module_required(MODULE)
@require_POST
def album_delete(request, band_id, pk):
    band = _band(request, band_id, edit=True)
    album = get_object_or_404(Album, pk=pk, band=band)
    title = album.title
    album.delete()
    messages.success(request, f"Albumas „{title}“ ištrintas (dainos ir setlistai liko).")
    return _redirect(request, reverse("bands:album_list", args=[band.pk]))


# ---------- nariai ----------

@module_required(MODULE)
def band_members(request, band_id):
    band = _band(request, band_id)
    form = BandMemberForm(band=band) if band.can_edit else None
    if request.method == "POST":
        band = _band(request, band_id, edit=True)
        form = BandMemberForm(request.POST, band=band)
        if form.is_valid():
            BandMember.objects.create(band=band, user=form.member)
            messages.success(request, f"{form.member.get_username()} pridėtas prie grupės „{band.name}“.")
            return redirect("bands:band_members", band_id=band.pk)
    members = band.members.select_related("user")
    return render(request, "bands/members.html", _ctx(request, band, "members", members=members, form=form))


@module_required(MODULE)
@require_POST
def band_member_remove(request, band_id, pk):
    band = _band(request, band_id)
    member = get_object_or_404(BandMember, pk=pk, band=band)
    if band.can_edit:
        member.delete()
        messages.success(request, f"{member.user.get_username()} pašalintas iš grupės.")
        return redirect("bands:band_members", band_id=band.pk)
    if member.user_id == request.user.pk:  # narys pats išeina iš grupės
        member.delete()
        messages.info(request, f"Išėjote iš grupės „{band.name}“.")
        return redirect("bands:index")
    raise PermissionDenied("Narius šalinti gali tik grupės administratorius.")
