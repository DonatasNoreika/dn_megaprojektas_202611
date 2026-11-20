from django.contrib import admin

from .models import Listener, Story, Telling


@admin.register(Story)
class StoryAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "created_at")
    search_fields = ("title", "user__username")


@admin.register(Listener)
class ListenerAdmin(admin.ModelAdmin):
    list_display = ("name", "user", "created_at")
    search_fields = ("name", "user__username")


@admin.register(Telling)
class TellingAdmin(admin.ModelAdmin):
    list_display = ("story", "listener", "told_on")
    search_fields = ("story__title", "listener__name")
