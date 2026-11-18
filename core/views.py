from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from .models import UserModule
from .modules import MODULES, enabled_keys, enabled_modules, get_module


def home(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return render(request, "core/home.html", {"modules": MODULES})


@login_required
def dashboard(request):
    keys = enabled_keys(request.user)
    items = [{"module": m, "enabled": m.key in keys} for m in MODULES]
    return render(request, "core/dashboard.html", {"items": items})


@login_required
@require_POST
def toggle_module(request, key):
    module = get_module(key)
    if module is None:
        raise Http404("Tokio modulio nėra")

    obj, created = UserModule.objects.get_or_create(
        user=request.user, key=key, defaults={"enabled": True}
    )
    if not created:
        obj.enabled = not obj.enabled
        obj.save(update_fields=["enabled", "updated_at"])

    # htmx užklausa – grąžinam tik kortelę + atnaujintą navigaciją (OOB)
    if request.headers.get("HX-Request"):
        return render(
            request,
            "core/partials/module_toggle_response.html",
            {
                "item": {"module": module, "enabled": obj.enabled},
                "nav_modules": enabled_modules(request.user),
            },
        )
    return redirect("dashboard")
