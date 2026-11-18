from django.contrib.auth.views import LogoutView
from django.urls import path

from . import views

urlpatterns = [
    path("prisijungti/", views.UserLoginView.as_view(), name="login"),
    path("atsijungti/", LogoutView.as_view(), name="logout"),
    path("registracija/", views.register, name="register"),
    path("tema/", views.toggle_theme, name="toggle_theme"),
    path("isvaizda/", views.set_ui_style, name="set_ui_style"),
]
