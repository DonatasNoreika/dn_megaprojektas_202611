from django.conf import settings
from django.contrib import admin
from django.urls import include, path, re_path
from django.views.static import serve as serve_static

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

if settings.DEBUG or settings.SERVE_FILES_FALLBACK:
    # Įkeltus failus atiduoda Django (su Range palaikymu, kad grotuve veiktų persukimas).
    # Serveryje juos turėtų atiduoti PythonAnywhere („Static files“, žr. DEPLOY.md) –
    # tada užklausos iki Django net neateina. Jei susiejimas nesukonfigūruotas ar klaidingas,
    # šis atsarginis variantas pasirūpina, kad svetainė ir administravimas vis tiek veiktų.
    urlpatterns.insert(
        0, re_path(rf"^{settings.MEDIA_URL.lstrip('/')}(?P<path>.+)$", serve_media)
    )

if not settings.DEBUG and settings.SERVE_FILES_FALLBACK:
    # DEBUG režime /static/ atiduoda runserver (iš app/static aplankų);
    # produkcijoje – surinkti failai iš STATIC_ROOT (po collectstatic).
    urlpatterns.insert(
        0,
        re_path(
            rf"^{settings.STATIC_URL.lstrip('/')}(?P<path>.+)$",
            serve_static,
            {"document_root": settings.STATIC_ROOT},
        ),
    )
