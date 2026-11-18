from django.contrib import admin

from .models import Album, AlbumTrack, Band, Setlist, SetlistSong, Song


class SetlistSongInline(admin.TabularInline):
    model = SetlistSong
    extra = 0


class AlbumTrackInline(admin.TabularInline):
    model = AlbumTrack
    extra = 0


@admin.register(Band)
class BandAdmin(admin.ModelAdmin):
    list_display = ("name", "owner", "created_at")


@admin.register(Song)
class SongAdmin(admin.ModelAdmin):
    list_display = ("title", "band", "duration", "starts_with")
    list_filter = ("band", "starts_with")
    search_fields = ("title",)


@admin.register(Album)
class AlbumAdmin(admin.ModelAdmin):
    list_display = ("title", "band", "year")
    inlines = [AlbumTrackInline]


@admin.register(Setlist)
class SetlistAdmin(admin.ModelAdmin):
    list_display = ("name", "band", "kind", "date", "venue")
    list_filter = ("kind", "band")
    inlines = [SetlistSongInline]
