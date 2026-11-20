from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path

from .media import serve_media

urlpatterns = [
    path("admin/", admin.site.urls),
    path("paskyra/", include("accounts.urls")),
    path("inventorius/", include("inventory.urls")),
    path("todo/", include("todo.urls")),
    path("grupes/", include("bands.urls")),
    path("pasakotojas/", include("storyteller.urls")),
    path("duomenys/", include("backup.urls")),
    path("", include("core.urls")),
]

if settings.DEBUG:
    # Kūrimo režime įkeltus failus atiduoda Django (su Range palaikymu, kad grotuve
    # veiktų persukimas). Serveryje /media/ ir /static/ atiduoda PythonAnywhere
    # („Static files“ nustatymai, žr. DEPLOY.md).
    urlpatterns.insert(
        0, re_path(rf"^{settings.MEDIA_URL.lstrip('/')}(?P<path>.+)$", serve_media)
    )
