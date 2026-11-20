import os

from django import forms
from django.contrib.auth import get_user_model

from core.forms import BootstrapFormMixin
from core.modules import enabled_keys

from .models import Item, ItemTransfer, Location

ALLOWED_EXT = {".jpg", ".jpeg", ".png", ".webp", ".gif"}
MAX_PHOTO_MB = 10  # jei JS veikia, failas būna ~0,1–0,5 MB


def _validate_image(f):
    if not f:
        return f
    ext = os.path.splitext(f.name)[1].lower()
    if ext not in ALLOWED_EXT:
        raise forms.ValidationError("Leidžiami formatai: JPG, PNG, WEBP, GIF.")
    if f.size > MAX_PHOTO_MB * 1024 * 1024:
        raise forms.ValidationError(f"Failas per didelis (daugiausia {MAX_PHOTO_MB} MB).")
    return f


def item_path_labels(user, exclude_ids=()):
    """[(id, 'Spinta › Dėžė › Kabelis'), ...] – vienai užklausai, be N+1."""
    rows = list(Item.objects.filter(user=user).values_list("id", "name", "parent_id"))
    by_id = {pk: (name, parent) for pk, name, parent in rows}

    def path(pk):
        parts, seen = [], set()
        while pk and pk in by_id and pk not in seen:
            seen.add(pk)
            name, pk = by_id[pk]
            parts.append(name)
        return " › ".join(reversed(parts))

    labels = [(pk, path(pk)) for pk, _, _ in rows if pk not in exclude_ids]
    return sorted(labels, key=lambda x: x[1].lower())


class ItemForm(BootstrapFormMixin, forms.ModelForm):
    remove_photo = forms.BooleanField(label="Pašalinti nuotrauką", required=False)

    class Meta:
        model = Item
        fields = ("name", "description", "location", "parent", "photo", "thumbnail")
        widgets = {
            "description": forms.Textarea(attrs={"rows": 3}),
            "photo": forms.FileInput(
                attrs={
                    "accept": "image/*",
                    "data-resize": "1",
                    "data-thumb": "id_thumbnail",
                    "data-preview": "photo-preview",
                    "data-info": "photo-info",
                }
            ),
            "thumbnail": forms.FileInput(attrs={"accept": "image/*"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["location"].queryset = Location.objects.filter(user=user)
        self.fields["location"].empty_label = "— Nenurodyta —"
        self.fields["location"].help_text = "Jei nenurodyta, naudojama tėvinio daikto vieta."

        exclude = set()
        if self.instance.pk:
            exclude = self.instance.descendant_ids() | {self.instance.pk}
        self.fields["parent"].queryset = Item.objects.filter(user=user).exclude(pk__in=exclude)
        self.fields["parent"].choices = [("", "— Nepriklauso jokiam daiktui —")] + item_path_labels(
            user, exclude
        )

    def clean_photo(self):
        f = self.cleaned_data.get("photo")
        if f and f != self.initial.get("photo"):
            _validate_image(f)
        return f

    def clean_thumbnail(self):
        f = self.cleaned_data.get("thumbnail")
        if f and f != self.initial.get("thumbnail"):
            _validate_image(f)
        return f


class LocationForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Location
        fields = ("name",)
        widgets = {"name": forms.TextInput(attrs={"placeholder": "pvz. Garažas, Sandėliukas"})}

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        qs = Location.objects.filter(user=self.user, name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Tokia vieta jau yra.")
        return name


class TransferForm(BootstrapFormMixin, forms.Form):
    """Daikto perdavimas kitam vartotojui (gavėjas nurodomas tiksliu vartotojo vardu)."""

    item = forms.TypedChoiceField(label="Daiktas", coerce=int)
    username = forms.CharField(
        label="Gavėjo vartotojo vardas",
        max_length=150,
        widget=forms.TextInput(attrs={
            "list": "transfer-recipients", "autocomplete": "off",
            "autocapitalize": "none", "spellcheck": "false",
        }),
        help_text="Įveskite tikslų vartotojo vardą, kuriuo gavėjas jungiasi prie sistemos.",
    )
    message = forms.CharField(
        label="Žinutė gavėjui", required=False,
        widget=forms.Textarea(attrs={"rows": 2, "placeholder": "Nebūtina"}),
    )

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        self.recipient = None
        self.item_obj = None
        pending = set(
            ItemTransfer.objects.filter(from_user=user, status=ItemTransfer.PENDING)
            .exclude(item__isnull=True).values_list("item_id", flat=True)
        )
        self.fields["item"].choices = [("", "— Pasirinkite daiktą —")] + [
            (pk, label) for pk, label in item_path_labels(user) if pk not in pending
        ]

    def clean_item(self):
        pk = self.cleaned_data["item"]
        item = Item.objects.filter(pk=pk, user=self.user).first()
        if item is None:
            raise forms.ValidationError("Daiktas nerastas.")
        if ItemTransfer.objects.filter(item=item, status=ItemTransfer.PENDING).exists():
            raise forms.ValidationError("Šis daiktas jau laukia perdavimo patvirtinimo.")
        self.item_obj = item
        return pk

    def clean_username(self):
        name = self.cleaned_data["username"].strip()
        recipient = get_user_model().objects.filter(username__iexact=name, is_active=True).first()
        if recipient is None:
            raise forms.ValidationError(f"Vartotojas „{name}“ nerastas. Patikrinkite vardą.")
        if recipient.pk == self.user.pk:
            raise forms.ValidationError("Sau perduoti daikto negalima.")
        if "inventory" not in enabled_keys(recipient):
            raise forms.ValidationError("Šis vartotojas nenaudoja daiktų inventorizacijos modulio.")
        self.recipient = recipient
        return recipient.get_username()
