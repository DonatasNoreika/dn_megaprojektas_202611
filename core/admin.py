from django.contrib import admin

from .models import UserModule


@admin.register(UserModule)
class UserModuleAdmin(admin.ModelAdmin):
    list_display = ("user", "key", "enabled", "updated_at")
    list_filter = ("key", "enabled")
    search_fields = ("user__username",)
