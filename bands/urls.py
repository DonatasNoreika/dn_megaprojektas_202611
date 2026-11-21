from django.urls import path

from . import views

app_name = "bands"

urlpatterns = [
    path("", views.index, name="index"),
    path("<int:band_id>/", views.band_detail, name="band_detail"),
    path("<int:band_id>/redaguoti/", views.band_edit, name="band_edit"),
    path("<int:band_id>/trinti/", views.band_delete, name="band_delete"),
    path("<int:band_id>/nariai/", views.band_members, name="band_members"),
    path("<int:band_id>/nariai/<int:pk>/salinti/", views.band_member_remove, name="band_member_remove"),
    # setlistai
    path("<int:band_id>/setlistai/", views.setlist_list, name="setlist_list"),
    path("<int:band_id>/setlistai/naujas/", views.setlist_create, name="setlist_create"),
    path("<int:band_id>/setlistai/<int:pk>/", views.setlist_detail, name="setlist_detail"),
    path("<int:band_id>/setlistai/<int:pk>/redaguoti/", views.setlist_edit, name="setlist_edit"),
    path("<int:band_id>/setlistai/<int:pk>/trinti/", views.setlist_delete, name="setlist_delete"),
    path("<int:band_id>/setlistai/<int:pk>/prideti/", views.setlist_add_song, name="setlist_add_song"),
    path("<int:band_id>/setlistai/<int:pk>/eiliskumas/", views.setlist_reorder, name="setlist_reorder"),
    path(
        "<int:band_id>/setlistai/<int:pk>/irasas/<int:entry_id>/salinti/",
        views.setlist_remove_song,
        name="setlist_remove_song",
    ),
    # dainos
    path("<int:band_id>/dainos/", views.song_list, name="song_list"),
    path("<int:band_id>/dainos/nauja/", views.song_create, name="song_create"),
    path("<int:band_id>/dainos/<int:pk>/", views.song_detail, name="song_detail"),
    path("<int:band_id>/dainos/<int:pk>/redaguoti/", views.song_edit, name="song_edit"),
    path("<int:band_id>/dainos/<int:pk>/trinti/", views.song_delete, name="song_delete"),
    path("<int:band_id>/dainos/<int:pk>/tekstas/", views.song_lyrics, name="song_lyrics"),
    # albumai
    path("<int:band_id>/albumai/", views.album_list, name="album_list"),
    path("<int:band_id>/albumai/naujas/", views.album_create, name="album_create"),
    path("<int:band_id>/albumai/<int:pk>/", views.album_detail, name="album_detail"),
    path("<int:band_id>/albumai/<int:pk>/redaguoti/", views.album_edit, name="album_edit"),
    path("<int:band_id>/albumai/<int:pk>/trinti/", views.album_delete, name="album_delete"),
    path("<int:band_id>/albumai/<int:pk>/prideti/", views.album_add_song, name="album_add_song"),
    path("<int:band_id>/albumai/<int:pk>/eiliskumas/", views.album_reorder, name="album_reorder"),
    path(
        "<int:band_id>/albumai/<int:pk>/daina/<int:track_id>/salinti/",
        views.album_remove_song,
        name="album_remove_song",
    ),
]
