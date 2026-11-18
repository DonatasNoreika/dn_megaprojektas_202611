from datetime import timedelta

from django.conf import settings
from django.db import models
from django.utils import timezone


class Project(models.Model):
    COLORS = [
        ("primary", "Mėlyna"),
        ("success", "Žalia"),
        ("danger", "Raudona"),
        ("warning", "Geltona"),
        ("info", "Žydra"),
        ("secondary", "Pilka"),
        ("dark", "Juoda"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="todo_projects"
    )
    name = models.CharField("Pavadinimas", max_length=100)
    color = models.CharField("Spalva", max_length=20, choices=COLORS, default="primary")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Projektas"
        verbose_name_plural = "Projektai"
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="unique_todo_project_name"),
        ]

    def __str__(self):
        return self.name


class Task(models.Model):
    PRIORITY_LOW, PRIORITY_NORMAL, PRIORITY_HIGH = 1, 2, 3
    PRIORITIES = [
        (PRIORITY_LOW, "Žema"),
        (PRIORITY_NORMAL, "Normali"),
        (PRIORITY_HIGH, "Aukšta"),
    ]

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="todo_tasks"
    )
    project = models.ForeignKey(
        Project,
        on_delete=models.SET_NULL,  # ištrynus projektą užduotys lieka "be projekto"
        null=True,
        blank=True,
        related_name="tasks",
        verbose_name="Projektas",
    )
    title = models.CharField("Užduotis", max_length=200)
    notes = models.TextField("Pastabos", blank=True)
    due_date = models.DateField("Terminas", null=True, blank=True)
    priority = models.PositiveSmallIntegerField(
        "Prioritetas", choices=PRIORITIES, default=PRIORITY_NORMAL
    )
    position = models.PositiveIntegerField("Eiliškumas", default=0, db_index=True)
    done = models.BooleanField("Atlikta", default=False)
    done_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["done", "position", "due_date", "-priority", "created_at"]
        verbose_name = "Užduotis"
        verbose_name_plural = "Užduotys"

    def __str__(self):
        return self.title

    @property
    def due_state(self):
        """overdue / today / tomorrow / week / later / None"""
        if not self.due_date:
            return None
        today = timezone.localdate()
        if self.due_date < today:
            return "overdue"
        if self.due_date == today:
            return "today"
        if self.due_date == today + timedelta(days=1):
            return "tomorrow"
        if self.due_date <= today + timedelta(days=7):
            return "week"
        return "later"

    def toggle(self):
        self.done = not self.done
        self.done_at = timezone.now() if self.done else None
        self.save(update_fields=["done", "done_at"])
