import os
import re

from django import forms

from core.forms import BootstrapFormMixin

from .models import Album, Band, Setlist, Song

AUDIO_EXT = {".mp3", ".wav", ".ogg", ".oga", ".m4a", ".aac", ".flac", ".opus", ".webm"}
# Garso failų dydis neribojamas (didelius failus Django rašo į laikiną failą diske, ne į RAM)


def parse_duration(value):
    """'3:45' / '1:02:30' / '225' -> sekundės."""
    value = (value or "").strip().replace(".", ":").replace(",", ":")
    if not value:
        return None
    if not re.fullmatch(r"\d+(:\d{1,2}){0,2}", value):
        raise forms.ValidationError("Įveskite trukmę formatu m:ss, pvz. 3:45.")
    parts = [int(p) for p in value.split(":")]
    if any(p >= 60 for p in parts[1:]):
        raise forms.ValidationError("Sekundės ir minutės turi būti mažesnės nei 60.")
    total = 0
    for p in parts:
        total = total * 60 + p
    return total


class BandForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Band
        fields = ("name", "description")
        widgets = {"description": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, owner=None, **kwargs):
        self.owner = owner
        super().__init__(*args, **kwargs)

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        qs = Band.objects.filter(owner=self.owner, name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Tokią grupę jau turite.")
        return name


class AlbumForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Album
        fields = ("title", "year", "description")
        widgets = {"description": forms.Textarea(attrs={"rows": 3})}


class SetlistForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Setlist
        fields = ("name", "kind", "date", "venue", "album", "notes")
        widgets = {
            "date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "notes": forms.Textarea(attrs={"rows": 3}),
            "name": forms.TextInput(attrs={"placeholder": "pvz. Koncertas „Tamsta“ klube"}),
        }
        help_texts = {
            "date": "Koncerto data – pagal ją rodomas artimiausias koncertas.",
            "venue": "Koncerto vieta.",
            "album": "Jei setlistas skirtas albumui.",
        }

    def __init__(self, *args, band=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["album"].queryset = Album.objects.filter(band=band)
        self.fields["album"].empty_label = "— Nėra —"


class SongForm(BootstrapFormMixin, forms.ModelForm):
    duration_text = forms.CharField(
        label="Trukmė", required=False, widget=forms.TextInput(attrs={"placeholder": "m:ss, pvz. 3:45"})
    )
    remove_audio = forms.BooleanField(label="Pašalinti garso failą", required=False)

    class Meta:
        model = Song
        fields = ("title", "starts_with", "audio", "lyrics")
        widgets = {
            "audio": forms.FileInput(attrs={"accept": "audio/*"}),
            "lyrics": forms.Textarea(attrs={"rows": 14, "class": "font-monospace"}),
        }

    field_order = ("title", "duration_text", "starts_with", "audio", "remove_audio", "lyrics")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["starts_with"].choices = [("", "— Nenurodyta —")] + list(Song.STARTERS)
        if self.instance.duration:
            from .templatetags.bands_tags import mmss

            self.initial["duration_text"] = mmss(self.instance.duration)

    def clean_duration_text(self):
        return parse_duration(self.cleaned_data.get("duration_text"))

    def clean_audio(self):
        f = self.cleaned_data.get("audio")
        if f and f != self.initial.get("audio"):
            ext = os.path.splitext(f.name)[1].lower()
            if ext not in AUDIO_EXT:
                raise forms.ValidationError("Leidžiami formatai: MP3, WAV, OGG, M4A, AAC, FLAC, OPUS.")
        return f

    def save(self, commit=True):
        song = super().save(commit=False)
        song.duration = self.cleaned_data.get("duration_text")
        if commit:
            song.save()
        return song


class BandMemberForm(BootstrapFormMixin, forms.Form):
    """Naujas grupės narys – nurodomas tiksliu vartotojo vardu."""

    username = forms.CharField(
        label="Vartotojo vardas",
        max_length=150,
        widget=forms.TextInput(attrs={
            "autocomplete": "off", "autocapitalize": "none", "spellcheck": "false",
            "placeholder": "Tikslus vartotojo vardas",
        }),
    )

    def __init__(self, *args, band=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.band = band
        self.member = None

    def clean_username(self):
        from django.contrib.auth import get_user_model
        from core.modules import enabled_keys

        name = self.cleaned_data["username"].strip()
        user = get_user_model().objects.filter(username__iexact=name, is_active=True).first()
        if user is None:
            raise forms.ValidationError(f"Vartotojas „{name}“ nerastas. Patikrinkite vardą.")
        if user.pk == self.band.owner_id:
            raise forms.ValidationError("Jūs esate šios grupės administratorius.")
        if self.band.members.filter(user=user).exists():
            raise forms.ValidationError("Šis vartotojas jau yra grupės narys.")
        if "bands" not in enabled_keys(user):
            raise forms.ValidationError("Šis vartotojas nėra įsijungęs muzikos grupių modulio.")
        self.member = user
        return user.get_username()
