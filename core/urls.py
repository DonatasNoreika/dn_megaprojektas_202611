from django.urls import path

from . import views

urlpatterns = [
    path("", views.home, name="home"),
    path("moduliai/", views.dashboard, name="dashboard"),
    path("moduliai/<str:key>/perjungti/", views.toggle_module, name="toggle_module"),
]
