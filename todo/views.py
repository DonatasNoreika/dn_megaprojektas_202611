from django.shortcuts import render

from core.decorators import module_required


@module_required("todo")
def index(request):
    return render(request, "todo/index.html")
