from django.urls import path

from . import views

app_name = "todo"

urlpatterns = [
    path("", views.index, name="index"),
    path("uzduotis/nauja/", views.task_create, name="task_create"),
    path("uzduotis/eiliskumas/", views.task_reorder, name="task_reorder"),
    path("uzduotis/<int:pk>/perjungti/", views.task_toggle, name="task_toggle"),
    path("uzduotis/<int:pk>/redaguoti/", views.task_edit, name="task_edit"),
    path("uzduotis/<int:pk>/trinti/", views.task_delete, name="task_delete"),
    path("projektas/naujas/", views.project_create, name="project_create"),
    path("projektas/<int:pk>/trinti/", views.project_delete, name="project_delete"),
]
