import hmac

from django import forms
from django.conf import settings
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from core.forms import BootstrapFormMixin


def registration_code_required():
    return settings.REGISTRATION_CODE_REQUIRED


def registration_open():
    """Registracija uždaryta, jei kodas privalomas, bet nenustatytas."""
    return not settings.REGISTRATION_CODE_REQUIRED or bool(settings.REGISTRATION_CODE)


def _normalize_code(value):
    return "".join((value or "").split()).upper()


class RegisterForm(BootstrapFormMixin, UserCreationForm):
    email = forms.EmailField(label="El. paštas", required=False)
    invite_code = forms.CharField(
        label="Kvietimo kodas",
        max_length=64,
        help_text="Registracija šiuo metu galima tik su kvietimo kodu.",
        widget=forms.TextInput(attrs={"autocomplete": "off", "autocapitalize": "characters"}),
    )

    class Meta:
        model = User
        fields = ("username", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not registration_code_required():
            del self.fields["invite_code"]
        # kvietimo kodas – pirmas laukas (jei jo nėra, order_fields jį tiesiog praleidžia)
        self.order_fields(["invite_code"])

    def clean_invite_code(self):
        entered = _normalize_code(self.cleaned_data.get("invite_code"))
        expected = _normalize_code(settings.REGISTRATION_CODE)
        # compare_digest – palyginimo laikas nepriklauso nuo sutampančių simbolių
        if not expected or not hmac.compare_digest(entered, expected):
            raise forms.ValidationError("Neteisingas kvietimo kodas.")
        return entered


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    pass
