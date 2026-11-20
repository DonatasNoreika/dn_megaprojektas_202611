from django.urls import path

from . import views

app_name = "inventory"

urlpatterns = [
    path("", views.index, name="index"),
    path("daiktas/naujas/", views.item_create, name="item_create"),
    path("daiktas/<int:pk>/", views.item_detail, name="item_detail"),
    path("daiktas/<int:pk>/redaguoti/", views.item_edit, name="item_edit"),
    path("daiktas/<int:pk>/trinti/", views.item_delete, name="item_delete"),
    path("perdavimai/", views.transfers, name="transfers"),
    path("perdavimai/naujas/", views.transfer_create, name="transfer_create"),
    path("perdavimai/<int:pk>/priimti/", views.transfer_accept, name="transfer_accept"),
    path("perdavimai/<int:pk>/atmesti/", views.transfer_decline, name="transfer_decline"),
    path("perdavimai/<int:pk>/atsaukti/", views.transfer_cancel, name="transfer_cancel"),
    path("vieta/nauja/", views.location_create, name="location_create"),
    path("vieta/<int:pk>/trinti/", views.location_delete, name="location_delete"),
]
