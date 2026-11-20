from django.contrib import admin

from .models import Item, ItemTransfer, Location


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


@admin.register(ItemTransfer)
class ItemTransferAdmin(admin.ModelAdmin):
    list_display = ("item_name", "from_user", "to_user", "status", "created_at", "decided_at")
    list_filter = ("status",)
    search_fields = ("item_name", "from_user__username", "to_user__username")
    raw_id_fields = ("item",)
