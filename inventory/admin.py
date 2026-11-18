from django.contrib import admin

from .models import Item, Location


@admin.register(Location)
class LocationAdmin(admin.ModelAdmin):
    list_display = ("name", "user")
    search_fields = ("name",)


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "location", "parent", "updated_at")
    list_filter = ("location",)
    search_fields = ("name", "description")
    raw_id_fields = ("parent",)
