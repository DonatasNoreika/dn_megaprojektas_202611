from django.conf import settings
from django.db import models
from django.utils import timezone


class Story(models.Model):
    """Istorija, kurią norisi papasakoti (lentelės eilutė)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="stories"
    )
    title = models.CharField("Istorija", max_length=200)
    notes = models.TextField("Pastabos", blank=True)
    position = models.PositiveIntegerField("Eiliškumas", default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "-created_at", "-id"]  # naujausios viršuje
        verbose_name = "Istorija"
        verbose_name_plural = "Istorijos"

    def __str__(self):
        return self.title


class Listener(models.Model):
    """Žmogus, kuriam norisi papasakoti (lentelės stulpelis)."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="story_listeners"
    )
    name = models.CharField("Vardas", max_length=100)
    notes = models.TextField("Pastabos", blank=True)
    position = models.PositiveIntegerField("Eiliškumas", default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["position", "created_at", "id"]
        verbose_name = "Klausytojas"
        verbose_name_plural = "Klausytojai"
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="unique_storyteller_listener_name"),
        ]

    def __str__(self):
        return self.name


class Telling(models.Model):
    """Pažymėtas „burbulas“: istorija papasakota šiam žmogui."""

    story = models.ForeignKey(Story, on_delete=models.CASCADE, related_name="tellings")
    listener = models.ForeignKey(Listener, on_delete=models.CASCADE, related_name="tellings")
    told_on = models.DateField("Papasakota", default=timezone.localdate)
    note = models.TextField("Pastabos", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-told_on"]
        verbose_name = "Papasakojimas"
        verbose_name_plural = "Papasakojimai"
        constraints = [
            models.UniqueConstraint(fields=["story", "listener"], name="unique_storyteller_telling"),
        ]

    def __str__(self):
        return f"{self.story} → {self.listener}"
