from django.contrib import messages
from django.db.models import Count
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import view_mode
from core.decorators import module_required

from .forms import ItemForm, LocationForm
from .models import Item, Location, delete_file

MODULE = "inventory"


def _is_htmx(request):
    return request.headers.get("HX-Request") and not request.headers.get(
        "HX-History-Restore-Request"
    )


def _htmx_redirect(request, url):
    if _is_htmx(request):
        response = HttpResponse(status=204)
        response["HX-Redirect"] = url
        return response
    return redirect(url)


def _sidebar_context(user, location_param, location_form=None):
    return {
        "locations": Location.objects.filter(user=user).annotate(count=Count("items")),
        "total_count": Item.objects.filter(user=user).count(),
        "no_location_count": Item.objects.filter(user=user, location__isnull=True).count(),
        "location_param": location_param,
        "location_form": location_form or LocationForm(user=user),
    }


# ---------- sąrašas ----------

@module_required(MODULE)
def index(request):
    user = request.user
    q = request.GET.get("q", "").strip()
    location_param = request.GET.get("location", "")

    items = (
        Item.objects.filter(user=user)
        .select_related("location", "parent__location", "parent__parent__location")
        .annotate(children_count=Count("children"))
    )

    current_location = None
    if location_param == "none":
        items = items.filter(location__isnull=True)
        title = "Be vietos"
    elif location_param.isdigit():
        current_location = Location.objects.filter(user=user, pk=location_param).first()
        if current_location:
            items = items.filter(location=current_location)
            title = current_location.name
        else:
            location_param, title = "", "Visi daiktai"
    else:
        location_param, title = "", "Visi daiktai"

    if q:
        items = items.filter(search_index__contains=q.lower())

    ctx = {
        "items": items,
        "q": q,
        "title": title,
        "current_location": current_location,
        "display": view_mode(request, "inventory"),
        "view_modes": [("grid", "Blokeliai", "view-grid"), ("list", "Sąrašas", "view-list")],
    }
    ctx.update(_sidebar_context(user, location_param))

    if _is_htmx(request):
        return render(request, "inventory/partials/grid_response.html", ctx)
    return render(request, "inventory/index.html", ctx)


# ---------- daiktas ----------

@module_required(MODULE)
def item_detail(request, pk):
    item = get_object_or_404(
        Item.objects.select_related("location", "parent"), pk=pk, user=request.user
    )
    children = (
        item.children.select_related("location", "parent__location")
        .annotate(children_count=Count("children"))
    )
    return render(
        request,
        "inventory/item_detail.html",
        {"item": item, "children": children, "ancestors": item.ancestors()},
    )


def _save_item(request, form, item_before=None):
    """Išsaugo daiktą ir sutvarko senus nuotraukų failus."""
    old_photo = item_before.photo.name if item_before else ""
    old_thumb = item_before.thumbnail.name if item_before else ""

    item = form.save(commit=False)
    item.user = request.user
    new_photo = "photo" in request.FILES
    new_thumb = "thumbnail" in request.FILES

    if form.cleaned_data.get("remove_photo") and not new_photo:
        item.photo = ""
        item.thumbnail = ""
    elif new_photo and not new_thumb:
        item.thumbnail = ""  # be JS miniatiūros nėra – rodoma pati nuotrauka
    elif new_thumb and not new_photo:
        item.thumbnail = old_thumb  # miniatiūra be nuotraukos ignoruojama

    item.save()

    if old_photo and old_photo != item.photo.name:
        delete_file(old_photo)
    if old_thumb and old_thumb != item.thumbnail.name:
        delete_file(old_thumb)
    return item


@module_required(MODULE)
def item_create(request):
    if request.method == "POST":
        form = ItemForm(request.POST, request.FILES, user=request.user)
        if form.is_valid():
            item = _save_item(request, form)
            messages.success(request, f"Daiktas „{item.name}“ pridėtas.")
            return redirect("inventory:item_detail", pk=item.pk)
    else:
        initial = {}
        parent = request.GET.get("parent", "")
        if parent.isdigit():
            initial["parent"] = parent
        location = request.GET.get("location", "")
        if location.isdigit():
            initial["location"] = location
        form = ItemForm(user=request.user, initial=initial)
    return render(request, "inventory/item_form.html", {"form": form})


@module_required(MODULE)
def item_edit(request, pk):
    item = get_object_or_404(Item, pk=pk, user=request.user)
    if request.method == "POST":
        before = Item.objects.get(pk=item.pk)
        form = ItemForm(request.POST, request.FILES, instance=item, user=request.user)
        if form.is_valid():
            item = _save_item(request, form, item_before=before)
            messages.success(request, "Pakeitimai išsaugoti.")
            return redirect("inventory:item_detail", pk=item.pk)
    else:
        form = ItemForm(instance=item, user=request.user)
    return render(request, "inventory/item_form.html", {"form": form, "item": item})


@module_required(MODULE)
@require_POST
def item_delete(request, pk):
    item = get_object_or_404(Item, pk=pk, user=request.user)
    parent_id, name = item.parent_id, item.name
    item.delete()
    messages.success(request, f"Daiktas „{name}“ ištrintas.")
    if parent_id:
        return _htmx_redirect(request, reverse("inventory:item_detail", args=[parent_id]))
    return _htmx_redirect(request, reverse("inventory:index"))


# ---------- vietos ----------

@module_required(MODULE)
@require_POST
def location_create(request):
    form = LocationForm(request.POST, user=request.user)
    location_param = request.POST.get("location", "")
    if form.is_valid():
        location = form.save(commit=False)
        location.user = request.user
        location.save()
        form = None
    return render(
        request,
        "inventory/partials/sidebar.html",
        _sidebar_context(request.user, location_param, location_form=form),
    )


@module_required(MODULE)
@require_POST
def location_delete(request, pk):
    location = get_object_or_404(Location, pk=pk, user=request.user)
    name = location.name
    location.delete()
    messages.success(request, f"Vieta „{name}“ ištrinta, jos daiktai liko be vietos.")
    return _htmx_redirect(request, reverse("inventory:index"))
