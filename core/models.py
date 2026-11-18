from django.conf import settings
from django.db import models

from .modules import MODULES


class UserModule(models.Model):
    """Kurie moduliai įjungti konkrečiam vartotojui."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="modules",
        verbose_name="Vartotojas",
    )
    key = models.CharField(
        "Modulis",
        max_length=50,
        choices=[(m.key, m.name) for m in MODULES],
    )
    enabled = models.BooleanField("Įjungtas", default=True)
    updated_at = models.DateTimeField("Atnaujinta", auto_now=True)

    class Meta:
        verbose_name = "Vartotojo modulis"
        verbose_name_plural = "Vartotojų moduliai"
        constraints = [
            models.UniqueConstraint(fields=["user", "key"], name="unique_user_module"),
        ]

    def __str__(self):
        state = "įjungtas" if self.enabled else "išjungtas"
        return f"{self.user} – {self.get_key_display()} ({state})"
