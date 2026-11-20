from django import forms

from core.forms import BootstrapFormMixin

from .models import Listener, Story, Telling


class StoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Story
        fields = ("title", "notes")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Kaip pasiklydau Romoje", "autofocus": True}),
            "notes": forms.Textarea(attrs={"rows": 3, "placeholder": "Apie ką istorija, ką nepamiršti paminėti"}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)


class ListenerForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Listener
        fields = ("name", "notes")
        widgets = {
            "name": forms.TextInput(attrs={"placeholder": "Tomas", "autofocus": True}),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        qs = Listener.objects.filter(user=self.user, name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Toks žmogus jau yra.")
        return name


class TellingForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Telling
        fields = ("told_on", "note")
        widgets = {
            "told_on": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "note": forms.Textarea(attrs={"rows": 3, "placeholder": "Kaip sureagavo, ką pridėjau…"}),
        }
