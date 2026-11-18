from django.conf import settings
from django.db import models


class Profile(models.Model):
    """Vartotojo nustatymai (kol kas – tik tema)."""

    THEME_LIGHT, THEME_DARK = "light", "dark"
    THEMES = [(THEME_LIGHT, "Šviesi"), (THEME_DARK, "Tamsi")]

    # Išvaizdos tema (stilius) – nepriklauso nuo šviesaus/tamsaus režimo
    STYLE_CLASSIC, STYLE_MODERN = "classic", "modern"
    STYLES = [(STYLE_CLASSIC, "Klasikinė"), (STYLE_MODERN, "Moderni")]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    theme = models.CharField("Režimas", max_length=10, choices=THEMES, default=THEME_LIGHT)
    ui_style = models.CharField("Išvaizda", max_length=20, choices=STYLES, default=STYLE_CLASSIC)

    class Meta:
        verbose_name = "Profilis"
        verbose_name_plural = "Profiliai"

    def __str__(self):
        return f"{self.user} profilis"


def get_profile(user):
    """Vartotojo profilis arba None (neprisijungusiam / dar nesukurtam)."""
    if not user or not user.is_authenticated:
        return None
    try:
        return user.profile
    except Profile.DoesNotExist:
        return None


def get_theme(user):
    profile = get_profile(user)
    return profile.theme if profile else Profile.THEME_LIGHT


def get_ui_style(user):
    profile = get_profile(user)
    return profile.ui_style if profile else Profile.STYLE_CLASSIC
