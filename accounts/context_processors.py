from .models import Profile, get_profile, get_theme


def theme(request):
    user = getattr(request, "user", None)
    profile = get_profile(user)
    return {
        "theme": get_theme(user),
        "ui_style": profile.ui_style if profile else Profile.STYLE_CLASSIC,
        "ui_styles": Profile.STYLES,
    }
