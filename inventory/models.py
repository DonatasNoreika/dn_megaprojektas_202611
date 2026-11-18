import os
import uuid

from django.conf import settings
from django.core.files.storage import default_storage
from django.db import models


def _upload_path(prefix, instance, filename):
    ext = os.path.splitext(filename)[1].lower() or ".jpg"
    # atsitiktinis vardas – failų vardai neatspėjami ir nesikerta
    return f"inventory/{instance.user_id}/{prefix}{uuid.uuid4().hex}{ext}"


def photo_path(instance, filename):
    return _upload_path("", instance, filename)


def thumb_path(instance, filename):
    return _upload_path("thumbs/", instance, filename)


def delete_file(name):
    if name and default_storage.exists(name):
        default_storage.delete(name)


class Location(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="inventory_locations"
    )
    name = models.CharField("Pavadinimas", max_length=100)
    description = models.TextField("Aprašymas", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Vieta"
        verbose_name_plural = "Vietos"
        constraints = [
            models.UniqueConstraint(fields=["user", "name"], name="unique_inventory_location"),
        ]

    def __str__(self):
        return self.name


class Item(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="inventory_items"
    )
    name = models.CharField("Pavadinimas", max_length=200)
    description = models.TextField("Aprašymas", blank=True)
    location = models.ForeignKey(
        Location,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="items",
        verbose_name="Vieta",
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,  # ištrynus tėvą, vaikai tampa savarankiškais daiktais
        null=True,
        blank=True,
        related_name="children",
        verbose_name="Priklauso daiktui",
    )
    photo = models.FileField("Nuotrauka", upload_to=photo_path, blank=True)
    thumbnail = models.FileField(upload_to=thumb_path, blank=True)
    # mažosiomis raidėmis – SQLite LIKE neskiria ą/Ą ir pan.
    search_index = models.TextField(blank=True, editable=False)
    created_at = models.DateTimeField("Sukurta", auto_now_add=True)
    updated_at = models.DateTimeField("Atnaujinta", auto_now=True)

    class Meta:
        ordering = ["name"]
        verbose_name = "Daiktas"
        verbose_name_plural = "Daiktai"

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        self.search_index = f"{self.name} {self.description}".lower()
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        photo, thumb = self.photo.name, self.thumbnail.name
        result = super().delete(*args, **kwargs)
        delete_file(photo)
        delete_file(thumb)
        return result

    # ---------- hierarchija ----------

    def ancestors(self):
        """Tėviniai daiktai nuo šakninio iki tiesioginio tėvo."""
        chain, seen, node = [], {self.pk}, self.parent
        while node is not None and node.pk not in seen:
            chain.append(node)
            seen.add(node.pk)
            node = node.parent
        return list(reversed(chain))

    @property
    def effective_location(self):
        """Sava vieta arba paveldėta iš artimiausio tėvo."""
        node, seen = self, set()
        while node is not None and node.pk not in seen:
            if node.location_id:
                return node.location
            seen.add(node.pk)
            node = node.parent
        return None

    @property
    def location_inherited(self):
        return self.location_id is None and self.effective_location is not None

    def descendant_ids(self):
        children = {}
        for pk, parent_id in Item.objects.filter(user_id=self.user_id).values_list("id", "parent_id"):
            children.setdefault(parent_id, []).append(pk)
        result, stack = set(), [self.pk]
        while stack:
            for child in children.get(stack.pop(), []):
                if child not in result:
                    result.add(child)
                    stack.append(child)
        return result

    @property
    def image_url(self):
        if self.thumbnail:
            return self.thumbnail.url
        if self.photo:
            return self.photo.url
        return ""
