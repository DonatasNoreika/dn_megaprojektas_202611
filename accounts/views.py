import json

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.contrib.auth.views import LoginView
from django.shortcuts import redirect, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from .forms import LoginForm, RegisterForm, registration_open
from .models import Profile


class UserLoginView(LoginView):
    template_name = "registration/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True


def register(request):
    if request.user.is_authenticated:
        return redirect("dashboard")

    if not registration_open():
        return render(request, "accounts/register.html", {"closed": True})

    if request.method == "POST":
        form = RegisterForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, "Registracija sėkminga! Įsijunkite norimus modulius.")
            return redirect("dashboard")
    else:
        form = RegisterForm()

    return render(request, "accounts/register.html", {"form": form})


@login_required
@require_POST
def toggle_theme(request):
    profile, _ = Profile.objects.get_or_create(user=request.user)
    profile.theme = Profile.THEME_LIGHT if profile.theme == Profile.THEME_DARK else Profile.THEME_DARK
    profile.save(update_fields=["theme"])

    if request.headers.get("HX-Request"):
        response = render(request, "partials/theme_toggle.html", {"theme": profile.theme})
        # <body hx-on:theme-changed> pakeičia <html data-bs-theme> be puslapio perkrovimo
        response["HX-Trigger"] = json.dumps({"theme-changed": profile.theme})
        return response

    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
    if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}):
        return redirect(next_url)
    return redirect("home")


def _back(request):
    next_url = request.POST.get("next") or request.META.get("HTTP_REFERER")
    if next_url and url_has_allowed_host_and_scheme(next_url, {request.get_host()}):
        return redirect(next_url)
    return redirect("home")


@login_required
@require_POST
def set_ui_style(request):
    style = request.POST.get("style")
    if style in dict(Profile.STYLES):
        profile, _ = Profile.objects.get_or_create(user=request.user)
        profile.ui_style = style
        profile.save(update_fields=["ui_style"])
    return _back(request)
