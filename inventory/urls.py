from django.urls import path

from . import views

app_name = "inventory"

urlpatterns = [
    path("", views.index, name="index"),
    path("daiktas/naujas/", views.item_create, name="item_create"),
    path("daiktas/<int:pk>/", views.item_detail, name="item_detail"),
    path("daiktas/<int:pk>/redaguoti/", views.item_edit, name="item_edit"),
    path("daiktas/<int:pk>/trinti/", views.item_delete, name="item_delete"),
    path("vieta/nauja/", views.location_create, name="location_create"),
    path("vieta/<int:pk>/trinti/", views.location_delete, name="location_delete"),
]
