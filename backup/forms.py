import os

from django import forms

from core.forms import BootstrapFormMixin


class ImportForm(BootstrapFormMixin, forms.Form):
    MODE_ADD, MODE_REPLACE = "add", "replace"

    db_file = forms.FileField(
        label="Duomenų bazė (.sqlite)",
        widget=forms.FileInput(attrs={"accept": ".sqlite,.sqlite3,.db"}),
    )
    files_zip = forms.FileField(
        label="Failų archyvas (.zip) – nebūtina",
        required=False,
        widget=forms.FileInput(attrs={"accept": ".zip"}),
        help_text="Jei nepridėsite, duomenys bus importuoti be nuotraukų ir garso failų.",
    )
    mode = forms.ChoiceField(
        label="Kaip importuoti",
        choices=[
            (MODE_ADD, "Pridėti prie esamų duomenų"),
            (MODE_REPLACE, "Pakeisti: ištrinti mano esamus inventoriaus ir grupių duomenis"),
        ],
        initial=MODE_ADD,
        widget=forms.RadioSelect,
    )
    confirm_replace = forms.BooleanField(
        label="Suprantu, kad mano esami inventoriaus ir grupių duomenys bus ištrinti",
        required=False,
    )

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # RadioSelect neturi gauti form-control klasės
        self.fields["mode"].widget.attrs["class"] = "form-check-input"

    def clean_db_file(self):
        f = self.cleaned_data["db_file"]
        if os.path.splitext(f.name)[1].lower() not in {".sqlite", ".sqlite3", ".db"}:
            raise forms.ValidationError("Pasirinkite .sqlite failą.")
        return f

    def clean_files_zip(self):
        f = self.cleaned_data.get("files_zip")
        if f and not f.name.lower().endswith(".zip"):
            raise forms.ValidationError("Pasirinkite .zip failą.")
        return f

    def clean(self):
        data = super().clean()
        if data.get("mode") == self.MODE_REPLACE and not data.get("confirm_replace"):
            self.add_error("confirm_replace", "Pažymėkite, jei tikrai norite pakeisti esamus duomenis.")
        return data
