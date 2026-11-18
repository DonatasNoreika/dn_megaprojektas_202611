from .modules import enabled_modules


def modules(request):
    """Įjungti moduliai prieinami visuose šablonuose (navigacijai)."""
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return {"nav_modules": []}
    return {"nav_modules": enabled_modules(user)}
