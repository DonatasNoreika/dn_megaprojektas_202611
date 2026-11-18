from .models import Profile, get_profile


def theme(request):
    profile = get_profile(getattr(request, "user", None))
    return {
        "theme": profile.theme if profile else Profile.THEME_LIGHT,
        "ui_style": profile.ui_style if profile else Profile.STYLE_CLASSIC,
        "ui_styles": Profile.STYLES,
    }
