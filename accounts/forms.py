from django import forms
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.contrib.auth.models import User

from core.forms import BootstrapFormMixin


class RegisterForm(BootstrapFormMixin, UserCreationForm):
    email = forms.EmailField(label="El. paštas", required=False)

    class Meta:
        model = User
        fields = ("username", "email")


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    pass
