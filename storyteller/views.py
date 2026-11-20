"""Pasakotojas: lentelė istorijos (eilutės) × žmonės (stulpeliai).

Numatytai lentelė tik skaitoma; ?edit=1 įjungia redagavimo režimą.
Būsena (edit, filter) keliauja su kiekviena užklausa: lentelėje – per paveldimą
hx-vals, modal'o formose – per paslėptus laukus.
"""
from urllib.parse import urlencode

from django.db.models import F
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.decorators import module_required

from .forms import ListenerForm, StoryForm, TellingForm
from .models import Listener, Story, Telling

MODULE = "storyteller"

FILTERS = {
    "all": "Visos",
    "untold": "Dar ne visiems papasakotos",
}


# ---------- pagalbinės funkcijos ----------

def _is_htmx(request):
    return request.headers.get("HX-Request") and not request.headers.get(
        "HX-History-Restore-Request"
    )


def _state(request):
    data = request.POST if request.method == "POST" else request.GET
    edit = data.get("edit") == "1"
    flt = data.get("filter", "all")
    if flt not in FILTERS:
        flt = "all"
    return edit, flt


def _index_url(edit, flt):
    params = {}
    if flt != "all":
        params["filter"] = flt
    if edit:
        params["edit"] = "1"
    url = reverse("storyteller:index")
    return f"{url}?{urlencode(params)}" if params else url


def _rows(user):
    """Lentelės eilutės rodymo tvarka: pirma dar ne visiems papasakotos, apačioje –
    papasakotos visiems; kiekvienos grupės viduje – pagal position (naujos – viršuje)."""
    stories = list(Story.objects.filter(user=user))
    listeners = list(Listener.objects.filter(user=user))
    tellings = {
        (t.story_id, t.listener_id): t
        for t in Telling.objects.filter(story__user=user)
    }

    rows = []
    for story in stories:
        cells, told = [], 0
        for listener in listeners:
            telling = tellings.get((story.pk, listener.pk))
            if telling:
                told += 1
            cells.append({"listener": listener, "telling": telling})
        rows.append({
            "story": story,
            "cells": cells,
            "told": told,
            "complete": bool(listeners) and told == len(listeners),
        })
    rows.sort(key=lambda r: r["complete"])  # stabilus rikiavimas – position tvarka išlieka
    return rows, listeners


def _board_context(user, edit, flt):
    rows, listeners = _rows(user)
    total = len(rows)
    if flt == "untold":
        rows = [r for r in rows if not r["complete"]]

    return {
        "edit": edit,
        "filter": flt,
        "filters": FILTERS,
        "rows": rows,
        "listeners": listeners,
        "total_stories": total,
        "hidden_count": total - len(rows),
        "colspan": max(len(listeners), 1) + 1,
    }


def _render_board(request, edit, flt, push=False, close_modal=False):
    ctx = _board_context(request.user, edit, flt)
    if _is_htmx(request):
        response = render(request, "storyteller/partials/board.html", ctx)
        if push:
            response["HX-Push-Url"] = _index_url(edit, flt)
        if close_modal:
            response["HX-Trigger"] = "st-close-modal"
        return response
    return render(request, "storyteller/index.html", ctx)


def _modal(request, template, ctx, errors=False):
    edit, flt = _state(request)
    ctx = {"edit": edit, "filter": flt, **ctx}
    response = render(request, template, ctx)
    if errors:
        # klaidų atveju perpiešiam tik modal'o turinį, lentelė lieka
        response["HX-Retarget"] = "#st-modal-content"
        response["HX-Reswap"] = "innerHTML"
    return response


def _object_form(request, form_class, instance, *, title, action, delete_url=None, delete_confirm=""):
    """Bendra istorijos / žmogaus kūrimo ir redagavimo logika (modal'e)."""
    if not _is_htmx(request):
        return redirect("storyteller:index")
    _, flt = _state(request)
    ctx = {
        "title": title,
        "action": action,
        "delete_url": delete_url,
        "delete_confirm": delete_confirm,
    }
    if request.method == "POST":
        form = form_class(request.POST, instance=instance, user=request.user)
        if form.is_valid():
            obj = form.save(commit=False)
            obj.user = request.user
            if instance is None and isinstance(obj, Story):
                # nauja istorija – sąrašo viršuje
                Story.objects.filter(user=request.user).update(position=F("position") + 1)
                obj.position = 0
            obj.save()
            return _render_board(request, True, flt, close_modal=True)
        return _modal(request, "storyteller/partials/object_modal.html", {**ctx, "form": form}, errors=True)
    form = form_class(instance=instance, user=request.user)
    return _modal(request, "storyteller/partials/object_modal.html", {**ctx, "form": form})


def _cell_objects(request, story, listener):
    story = get_object_or_404(Story, pk=story, user=request.user)
    listener = get_object_or_404(Listener, pk=listener, user=request.user)
    return story, listener


# ---------- lentelė ----------

@module_required(MODULE)
def index(request):
    edit, flt = _state(request)
    return _render_board(request, edit, flt, push=True)


# ---------- istorijos ----------

@module_required(MODULE)
def story_create(request):
    return _object_form(
        request, StoryForm, None,
        title="Nauja istorija", action=reverse("storyteller:story_create"),
    )


@module_required(MODULE)
def story_edit(request, pk):
    story = get_object_or_404(Story, pk=pk, user=request.user)
    return _object_form(
        request, StoryForm, story,
        title="Istorija", action=reverse("storyteller:story_edit", args=[pk]),
        delete_url=reverse("storyteller:story_delete", args=[pk]),
        delete_confirm=f"Ištrinti istoriją „{story.title}“ kartu su visomis jos žymomis?",
    )


@module_required(MODULE)
@require_POST
def story_delete(request, pk):
    get_object_or_404(Story, pk=pk, user=request.user).delete()
    _, flt = _state(request)
    return _render_board(request, True, flt, close_modal=True)


@module_required(MODULE)
@require_POST
def story_reorder(request):
    """Gauna matomų istorijų id nauja tvarka (order=3&order=1&...).

    Kai filtras paslepia dalį istorijų, perrikiuojamos tik matomos – jos sudedamos
    į tas pačias vietas, kurias užėmė, o paslėptos lieka savo vietose.
    """
    posted = [int(x) for x in request.POST.getlist("order") if x.isdigit()]
    stories = [r["story"] for r in _rows(request.user)[0]]  # tokia tvarka, kokia rodoma
    by_pk = {s.pk: s for s in stories}
    moved = [by_pk[pk] for pk in dict.fromkeys(posted) if pk in by_pk]
    moved_ids = {s.pk for s in moved}
    it = iter(moved)
    ordered = [next(it) if s.pk in moved_ids else s for s in stories]
    for index, story in enumerate(ordered, start=1):
        story.position = index
    Story.objects.bulk_update(ordered, ["position"])
    return HttpResponse(status=204)  # DOM jau atnaujintas naršyklėje


# ---------- žmonės ----------

@module_required(MODULE)
def listener_create(request):
    return _object_form(
        request, ListenerForm, None,
        title="Naujas žmogus", action=reverse("storyteller:listener_create"),
    )


@module_required(MODULE)
def listener_edit(request, pk):
    listener = get_object_or_404(Listener, pk=pk, user=request.user)
    return _object_form(
        request, ListenerForm, listener,
        title="Žmogus", action=reverse("storyteller:listener_edit", args=[pk]),
        delete_url=reverse("storyteller:listener_delete", args=[pk]),
        delete_confirm=f"Ištrinti „{listener.name}“ kartu su visomis jo žymomis?",
    )


@module_required(MODULE)
@require_POST
def listener_delete(request, pk):
    get_object_or_404(Listener, pk=pk, user=request.user).delete()
    _, flt = _state(request)
    return _render_board(request, True, flt, close_modal=True)


# ---------- langeliai („burbulai“) ----------

@module_required(MODULE)
@require_POST
def telling_mark(request, story, listener):
    """Redagavimo režime paspaustas tuščias burbulas: pažymim su šiandienos data."""
    story, listener = _cell_objects(request, story, listener)
    Telling.objects.get_or_create(
        story=story, listener=listener, defaults={"told_on": timezone.localdate()}
    )
    _, flt = _state(request)
    return _render_board(request, True, flt)


@module_required(MODULE)
def telling_detail(request, story, listener):
    """Skaitymo režime – data ir pastabos; redagavimo režime – jų forma."""
    if not _is_htmx(request):
        return redirect("storyteller:index")
    story, listener = _cell_objects(request, story, listener)
    telling = get_object_or_404(Telling, story=story, listener=listener)
    edit, flt = _state(request)
    ctx = {"story": story, "listener": listener, "telling": telling}

    if request.method == "POST":
        form = TellingForm(request.POST, instance=telling)
        if form.is_valid():
            form.save()
            return _render_board(request, True, flt, close_modal=True)
        return _modal(request, "storyteller/partials/telling_modal.html", {**ctx, "form": form}, errors=True)

    form = TellingForm(instance=telling) if edit else None
    return _modal(request, "storyteller/partials/telling_modal.html", {**ctx, "form": form})


@module_required(MODULE)
@require_POST
def telling_delete(request, story, listener):
    story, listener = _cell_objects(request, story, listener)
    Telling.objects.filter(story=story, listener=listener).delete()
    _, flt = _state(request)
    return _render_board(request, True, flt, close_modal=True)
