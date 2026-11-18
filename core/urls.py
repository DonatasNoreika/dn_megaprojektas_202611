from django.urls import path

from . import pwa, views

urlpatterns = [
    # PWA / Android programa
    path("manifest.webmanifest", pwa.manifest, name="pwa_manifest"),
    path("sw.js", pwa.service_worker, name="pwa_sw"),
    path("offline/", pwa.offline, name="pwa_offline"),
    path(".well-known/assetlinks.json", pwa.assetlinks, name="assetlinks"),

    path("", views.home, name="home"),
    path("moduliai/", views.dashboard, name="dashboard"),
    path("moduliai/<str:key>/perjungti/", views.toggle_module, name="toggle_module"),
]
