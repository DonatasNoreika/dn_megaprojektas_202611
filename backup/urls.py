from django.urls import path

from . import views

app_name = "backup"

urlpatterns = [
    path("", views.index, name="index"),
    path("eksportas/duomenys/", views.export_db, name="export_db"),
    path("eksportas/failai/", views.export_files, name="export_files"),
]
