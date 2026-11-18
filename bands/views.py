from django.shortcuts import render

from core.decorators import module_required


@module_required("bands")
def index(request):
    return render(request, "bands/index.html")
