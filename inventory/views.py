from django.shortcuts import render

from core.decorators import module_required


@module_required("inventory")
def index(request):
    return render(request, "inventory/index.html")
