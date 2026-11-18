from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("paskyra/", include("accounts.urls")),
    path("inventorius/", include("inventory.urls")),
    path("todo/", include("todo.urls")),
    path("grupes/", include("bands.urls")),
    path("", include("core.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
