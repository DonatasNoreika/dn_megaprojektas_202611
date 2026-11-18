from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect

from .modules import enabled_keys, get_module


def module_required(key):
    """Leidžia pasiekti rodinį tik jei vartotojas įsijungęs modulį `key`."""

    def decorator(view_func):
        @login_required
        @wraps(view_func)
        def wrapper(request, *args, **kwargs):
            if key not in enabled_keys(request.user):
                module = get_module(key)
                name = module.name if module else key
                messages.warning(request, f"Modulis „{name}“ neįjungtas. Įjunkite jį čia.")
                return redirect("dashboard")
            return view_func(request, *args, **kwargs)

        return wrapper

    return decorator
