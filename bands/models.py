import os
import uuid

from django.conf import settings
from django.core.files.storage import default_storage
from django.db import models, transaction
from django.db.models.signals import post_delete
from django.dispatch import receiver
from django.utils import timezone


class Band(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bands"
    )
    name = models.CharField("Pavadinimas", max_length=100)
    description = models.TextField("Aprašymas", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Grupė"
        verbose_name_plural = "Grupės"
        constraints = [
            models.UniqueConstraint(fields=["owner", "name"], name="unique_band_name"),
        ]

    def __str__(self):
        return self.name

    @classmethod
    def visible_to(cls, user):
        """Grupės, kurias vartotojas gali matyti: savo (administratorius) ir tos, kuriose yra narys."""
        return cls.objects.filter(models.Q(owner=user) | models.Q(members__user=user)).distinct()


class BandMember(models.Model):
    """Grupės narys: mato visą grupės informaciją, bet negali jos keisti.
    Redaguoti gali tik grupės kūrėjas (Band.owner) – administratorius."""

    band = models.ForeignKey(Band, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="band_memberships"
    )
    added_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["user__username"]
        verbose_name = "Grupės narys"
        verbose_name_plural = "Grupės nariai"
        constraints = [
            models.UniqueConstraint(fields=["band", "user"], name="unique_band_member"),
        ]

    def __str__(self):
        return f"{self.user} @ {self.band}"


class Album(models.Model):
    band = models.ForeignKey(Band, on_delete=models.CASCADE, related_name="albums")
    title = models.CharField("Pavadinimas", max_length=200)
    year = models.PositiveSmallIntegerField("Metai", null=True, blank=True)
    description = models.TextField("Aprašymas", blank=True)
    songs = models.ManyToManyField("Song", through="AlbumTrack", related_name="albums")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-year", "title"]
        verbose_name = "Albumas"
        verbose_name_plural = "Albumai"

    def __str__(self):
        return f"{self.title} ({self.year})" if self.year else self.title


def audio_path(instance, filename):
    ext = os.path.splitext(filename)[1].lower() or ".mp3"
    return f"bands/{instance.band_id}/audio/{uuid.uuid4().hex}{ext}"


class Song(models.Model):
    STARTERS = [
        ("drums", "Būgnai"),
        ("guitar", "Gitara"),
        ("bass", "Bosas"),
        ("synth", "Sintezatorius / klavišiniai"),
        ("vocals", "Vokalas"),
        ("all", "Visi kartu"),
        ("other", "Kita"),
    ]
    STARTER_ICONS = {
        "drums": "🥁",
        "guitar": "🎸",
        "bass": "🎸",  # atskiriamas CSS (kita spalva + „B“ ženkliukas)
        "synth": "🎹",
        "vocals": "🎤",
        "all": "👥",
        "other": "🎵",
    }

    band = models.ForeignKey(Band, on_delete=models.CASCADE, related_name="songs")
    title = models.CharField("Pavadinimas", max_length=200)
    duration = models.PositiveIntegerField("Trukmė (s)", null=True, blank=True)
    starts_with = models.CharField("Dainą pradeda", max_length=20, choices=STARTERS, blank=True)
    audio = models.FileField("Garso failas", upload_to=audio_path, blank=True)
    lyrics = models.TextField("Tekstas", blank=True)
    search_index = models.CharField(max_length=200, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["title"]
        verbose_name = "Daina"
        verbose_name_plural = "Dainos"

    def __str__(self):
        return self.title

    def save(self, *args, **kwargs):
        self.search_index = self.title.lower()
        super().save(*args, **kwargs)

    @property
    def starter_icon(self):
        return self.STARTER_ICONS.get(self.starts_with, "")


@receiver(post_delete, sender=Song)
def _delete_song_audio(sender, instance, **kwargs):
    # veikia ir kaskadiniam trynimui (pvz. ištrynus visą grupę);
    # failas trinamas tik sėkmingai užbaigus DB transakciją
    name = instance.audio.name
    if name:
        transaction.on_commit(
            lambda: default_storage.exists(name) and default_storage.delete(name)
        )


class AlbumTrack(models.Model):
    """Albumo daina su eilės numeriu."""

    album = models.ForeignKey(Album, on_delete=models.CASCADE, related_name="tracks")
    song = models.ForeignKey(Song, on_delete=models.CASCADE, related_name="album_tracks")
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "Albumo daina"
        verbose_name_plural = "Albumo dainos"
        constraints = [
            models.UniqueConstraint(fields=["album", "song"], name="unique_album_song"),
        ]

    def __str__(self):
        return f"{self.album}: {self.position}. {self.song}"


class Setlist(models.Model):
    KIND_CONCERT, KIND_ALBUM, KIND_OTHER = "concert", "album", "other"
    KINDS = [
        (KIND_CONCERT, "Koncertas"),
        (KIND_ALBUM, "Albumas"),
        (KIND_OTHER, "Kita (repeticija ir pan.)"),
    ]

    band = models.ForeignKey(Band, on_delete=models.CASCADE, related_name="setlists")
    name = models.CharField("Pavadinimas", max_length=200)
    kind = models.CharField("Tipas", max_length=20, choices=KINDS, default=KIND_CONCERT)
    date = models.DateField("Data", null=True, blank=True)
    venue = models.CharField("Vieta", max_length=200, blank=True)
    album = models.ForeignKey(
        Album,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="setlists",
        verbose_name="Albumas",
    )
    notes = models.TextField("Pastabos", blank=True)
    songs = models.ManyToManyField(Song, through="SetlistSong", related_name="setlists")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["date", "name"]
        verbose_name = "Setlistas"
        verbose_name_plural = "Setlistai"

    def __str__(self):
        return self.name

    @property
    def kind_icon(self):
        return {"concert": "🎤", "album": "💿"}.get(self.kind, "📋")

    @property
    def kind_icon_name(self):
        """Ikonos vardas {% icon %} žymei."""
        return {"concert": "mic", "album": "disc"}.get(self.kind, "setlist")

    @property
    def days_until(self):
        if self.date:
            return (self.date - timezone.localdate()).days
        return None


class SetlistSong(models.Model):
    setlist = models.ForeignKey(Setlist, on_delete=models.CASCADE, related_name="entries")
    song = models.ForeignKey(Song, on_delete=models.CASCADE, related_name="setlist_entries")
    position = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["position", "id"]
        verbose_name = "Setlisto daina"
        verbose_name_plural = "Setlisto dainos"
        constraints = [
            models.UniqueConstraint(fields=["setlist", "song"], name="unique_setlist_song"),
        ]

    def __str__(self):
        return f"{self.setlist}: {self.position}. {self.song}"
