import re

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Case, Count, Exists, OuterRef, Q, Value, When
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from accounts.models import view_mode
from core.decorators import module_required

from .forms import ItemForm, LocationForm, TransferForm
from .models import Item, ItemTransfer, Location, delete_file

MODULE = "inventory"

# daikto ID paieškoje, kaip užrašyta ant lipduko: 146, #146, ID 146, DN-146
ITEM_ID_RE = re.compile(r"(?:#|id|dn)?[\s-]*(\d{1,9})", re.IGNORECASE | re.ASCII)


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
        .annotate(
            children_count=Count("children"),
            pending_transfer=Exists(
                ItemTransfer.objects.filter(item=OuterRef("pk"), status=ItemTransfer.PENDING)
            ),
        )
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
        match = Q(search_index__contains=q.lower())
        id_match = ITEM_ID_RE.fullmatch(q)
        if id_match:
            item_id = int(id_match.group(1))
            items = items.filter(match | Q(pk=item_id)).order_by(
                Case(When(pk=item_id, then=Value(0)), default=Value(1)), "name"
            )
        else:
            items = items.filter(match)

    ctx = {
        "items": items,
        "q": q,
        "title": title,
        "current_location": current_location,
        "display": view_mode(request, "inventory"),
        "view_modes": [("grid", "Blokeliai", "view-grid"), ("list", "Sąrašas", "view-list")],
        "incoming_count": ItemTransfer.objects.filter(to_user=user, status=ItemTransfer.PENDING).count(),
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
    pending = ItemTransfer.objects.filter(item=item, status=ItemTransfer.PENDING).select_related("to_user").first()
    return render(
        request,
        "inventory/item_detail.html",
        {"item": item, "children": children, "ancestors": item.ancestors(), "pending_transfer": pending},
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


# ---------- perdavimai ----------

def _recent_recipients(user):
    """Vartotojai, kuriems jau buvo perduota – pasiūlymams (<datalist>)."""
    return list(
        get_user_model().objects.filter(inventory_transfers_received__from_user=user)
        .distinct().order_by("username").values_list("username", flat=True)[:50]
    )


@module_required(MODULE)
def transfers(request):
    user = request.user
    qs = ItemTransfer.objects.select_related("from_user", "to_user", "item")
    return render(request, "inventory/transfers.html", {
        "incoming": qs.filter(to_user=user, status=ItemTransfer.PENDING),
        "outgoing": qs.filter(from_user=user, status=ItemTransfer.PENDING),
        "history": qs.filter(Q(to_user=user) | Q(from_user=user)).exclude(status=ItemTransfer.PENDING)[:100],
    })


@module_required(MODULE)
def transfer_create(request):
    user = request.user
    if request.method == "POST":
        form = TransferForm(request.POST, user=user)
        if form.is_valid():
            item = form.item_obj
            ItemTransfer.objects.create(
                item=item,
                from_user=user,
                to_user=form.recipient,
                item_name=item.name,
                item_count=1 + len(item.descendant_ids()),
                message=form.cleaned_data["message"],
            )
            messages.success(
                request,
                f"Daiktas „{item.name}“ laukia, kol {form.recipient.get_username()} patvirtins perdavimą.",
            )
            return redirect("inventory:transfers")
    else:
        initial = {}
        item_param = request.GET.get("item", "")
        if item_param.isdigit():
            initial["item"] = int(item_param)
        form = TransferForm(user=user, initial=initial)

    item = None
    item_value = form["item"].value()
    if str(item_value or "").isdigit():
        item = Item.objects.filter(pk=item_value, user=user).first()
    return render(request, "inventory/transfer_form.html", {
        "form": form, "item": item, "recipients": _recent_recipients(user),
    })


def _close(transfer, status):
    transfer.status = status
    transfer.decided_at = timezone.now()
    transfer.save(update_fields=["status", "decided_at"])


@module_required(MODULE)
@require_POST
def transfer_accept(request, pk):
    user = request.user
    with transaction.atomic():
        transfer = get_object_or_404(
            ItemTransfer.objects.select_related("item", "from_user"),
            pk=pk, to_user=user, status=ItemTransfer.PENDING,
        )
        item = transfer.item
        if item is None or item.user_id != transfer.from_user_id:
            _close(transfer, ItemTransfer.CANCELLED)
            messages.error(request, f"Daiktas „{transfer.item_name}“ nebeprieinamas – perdavimas atšauktas.")
            return redirect("inventory:transfers")

        ids = item.descendant_ids() | {item.pk}
        now = timezone.now()
        # visas daiktas su turiniu pereina gavėjui; siuntėjo vietos gavėjui nieko nereiškia
        Item.objects.filter(pk__in=ids).update(user=user, location=None, updated_at=now)
        Item.objects.filter(pk=item.pk).update(parent=None)
        _close(transfer, ItemTransfer.ACCEPTED)
        # kiti laukiantys šių daiktų perdavimai nebeaktualūs
        ItemTransfer.objects.filter(item_id__in=ids, status=ItemTransfer.PENDING).update(
            status=ItemTransfer.CANCELLED, decided_at=now
        )

    extra = f" (kartu su {len(ids) - 1} daiktais viduje)" if len(ids) > 1 else ""
    messages.success(request, f"Daiktas „{item.name}“ priimtas{extra}. Priskirkite jam vietą.")
    return redirect("inventory:item_detail", pk=item.pk)


@module_required(MODULE)
@require_POST
def transfer_decline(request, pk):
    transfer = get_object_or_404(ItemTransfer, pk=pk, to_user=request.user, status=ItemTransfer.PENDING)
    _close(transfer, ItemTransfer.DECLINED)
    messages.info(request, f"Daiktas „{transfer.item_name}“ atmestas – jis liks savininkui.")
    return redirect("inventory:transfers")


@module_required(MODULE)
@require_POST
def transfer_cancel(request, pk):
    transfer = get_object_or_404(ItemTransfer, pk=pk, from_user=request.user, status=ItemTransfer.PENDING)
    _close(transfer, ItemTransfer.CANCELLED)
    messages.info(request, f"Daikto „{transfer.item_name}“ perdavimas atšauktas.")
    if transfer.item_id and request.POST.get("next") == "item":
        return redirect("inventory:item_detail", pk=transfer.item_id)
    return redirect("inventory:transfers")
