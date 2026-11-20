from django.urls import path

from . import views

app_name = "storyteller"

urlpatterns = [
    path("", views.index, name="index"),
    path("istorija/nauja/", views.story_create, name="story_create"),
    path("istorija/eiliskumas/", views.story_reorder, name="story_reorder"),
    path("istorija/<int:pk>/", views.story_edit, name="story_edit"),
    path("istorija/<int:pk>/trinti/", views.story_delete, name="story_delete"),
    path("zmogus/naujas/", views.listener_create, name="listener_create"),
    path("zmogus/<int:pk>/", views.listener_edit, name="listener_edit"),
    path("zmogus/<int:pk>/trinti/", views.listener_delete, name="listener_delete"),
    path("langelis/<int:story>/<int:listener>/", views.telling_detail, name="telling"),
    path("langelis/<int:story>/<int:listener>/pazymeti/", views.telling_mark, name="telling_mark"),
    path("langelis/<int:story>/<int:listener>/atzymeti/", views.telling_delete, name="telling_delete"),
]
