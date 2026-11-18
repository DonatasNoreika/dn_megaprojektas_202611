from django import forms

from core.forms import BootstrapFormMixin

from .models import Project, Task


class TaskForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Task
        fields = ("title", "project", "due_date", "priority")
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "Nauja užduotis…", "autofocus": True}),
            "due_date": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].queryset = Project.objects.filter(user=user)
        self.fields["project"].empty_label = "— Be projekto —"


class TaskEditForm(TaskForm):
    class Meta(TaskForm.Meta):
        fields = ("title", "project", "due_date", "priority", "notes")
        widgets = {
            **TaskForm.Meta.widgets,
            "title": forms.TextInput(),
            "notes": forms.Textarea(attrs={"rows": 2}),
        }


class ProjectForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Project
        fields = ("name", "color")
        widgets = {"name": forms.TextInput(attrs={"placeholder": "Projekto pavadinimas"})}

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        qs = Project.objects.filter(user=self.user, name__iexact=name)
        if self.instance.pk:
            qs = qs.exclude(pk=self.instance.pk)
        if qs.exists():
            raise forms.ValidationError("Toks projektas jau yra.")
        return name
