from datetime import timedelta
from urllib.parse import urlencode

from django.db.models import Count, F, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.decorators import module_required

from .forms import ProjectForm, TaskEditForm, TaskForm
from .models import Project, Task

MODULE = "todo"

VIEWS = {
    "active": "Visos aktyvios",
    "today": "Šiandien",
    "upcoming": "Artimiausios 7 d.",
    "done": "Atliktos",
}

GROUPS = [
    ("overdue", "Vėluoja", "danger"),
    ("today", "Šiandien", "warning"),
    ("tomorrow", "Rytoj", "primary"),
    ("week", "Šią savaitę", "info"),
    ("later", "Vėliau", "secondary"),
    (None, "Be termino", "light"),
]


# ---------- pagalbinės funkcijos ----------

def _is_htmx(request):
    return request.headers.get("HX-Request") and not request.headers.get(
        "HX-History-Restore-Request"
    )


def _state(request):
    """Dabartinis filtras (view) ir projektas – iš GET arba POST."""
    data = request.POST if request.method == "POST" else request.GET
    view = data.get("view", "active")
    if view not in VIEWS:
        view = "active"
    return view, data.get("project", "")


def _board_url(view, project):
    params = {}
    if view != "active":
        params["view"] = view
    if project:
        params["project"] = project
    url = reverse("todo:index")
    return f"{url}?{urlencode(params)}" if params else url


def _group_tasks(tasks):
    buckets = {key: [] for key, _, _ in GROUPS}
    for task in tasks:
        buckets[task.due_state].append(task)
    return [
        {"title": title, "css": css, "tasks": buckets[key]}
        for key, title, css in GROUPS
        if buckets[key]
    ]


def _sidebar_context(user, today):
    week = today + timedelta(days=7)
    # aliasai su "_n" priesaga: alias "done" susikirstų su modelio lauku `done`
    # (Django FieldError: "Cannot compute Count('done'): 'done' is an aggregate")
    raw = Task.objects.filter(user=user).aggregate(
        active_n=Count("id", filter=Q(done=False)),
        today_n=Count("id", filter=Q(done=False, due_date__lte=today)),
        upcoming_n=Count("id", filter=Q(done=False, due_date__gt=today, due_date__lte=week)),
        done_n=Count("id", filter=Q(done=True)),
        no_project_n=Count("id", filter=Q(done=False, project__isnull=True)),
    )
    counts = {key.removesuffix("_n"): value for key, value in raw.items()}
    projects = list(
        Project.objects.filter(user=user).annotate(
            total=Count("tasks"),
            open=Count("tasks", filter=Q(tasks__done=False)),
        )
    )
    for p in projects:
        p.percent = round((p.total - p.open) * 100 / p.total) if p.total else 0
    return {"counts": counts, "projects": projects}


def _board_context(request, view, project_param, form=None, project_form=None):
    user = request.user
    today = timezone.localdate()
    tasks = Task.objects.filter(user=user).select_related("project")

    current_project = None
    if project_param == "none":
        tasks = tasks.filter(project__isnull=True)
    elif project_param.isdigit():
        current_project = Project.objects.filter(user=user, pk=project_param).first()
        if current_project:
            tasks = tasks.filter(project=current_project)
        else:
            project_param = ""
    else:
        project_param = ""

    if view == "done":
        tasks = tasks.filter(done=True).order_by("-done_at")[:200]
        groups = [{"title": "Atliktos", "css": "success", "tasks": list(tasks)}] if tasks else []
    else:
        tasks = tasks.filter(done=False)
        if view == "today":
            tasks = tasks.filter(due_date__lte=today)
        elif view == "upcoming":
            tasks = tasks.filter(due_date__gt=today, due_date__lte=today + timedelta(days=7))
        # grupės sudaromos pagal terminą, o grupės viduje – rankinė tvarka (position)
        tasks = tasks.order_by(
            "position", F("due_date").asc(nulls_last=True), "-priority", "created_at"
        )
        groups = _group_tasks(tasks)

    if form is None:
        initial = {"project": current_project}
        if view == "today":
            initial["due_date"] = today
        form = TaskForm(user=user, initial=initial)

    if current_project:
        title = current_project.name
    elif project_param == "none":
        title = "Be projekto"
    else:
        title = VIEWS[view]

    ctx = {
        "view": view,
        "views": VIEWS,
        "project_param": project_param,
        "current_project": current_project,
        "board_title": title,
        "groups": groups,
        "form": form,
        "project_form": project_form or ProjectForm(user=user),
    }
    ctx.update(_sidebar_context(user, today))
    return ctx


def _render_board(request, view, project, push=False, **kwargs):
    ctx = _board_context(request, view, project, **kwargs)
    if _is_htmx(request):
        response = render(request, "todo/partials/board_response.html", ctx)
        if push:
            response["HX-Push-Url"] = _board_url(ctx["view"], ctx["project_param"])
        return response
    return render(request, "todo/index.html", ctx)


# ---------- rodiniai ----------

@module_required(MODULE)
def index(request):
    view, project = _state(request)
    return _render_board(request, view, project)


@module_required(MODULE)
@require_POST
def task_create(request):
    view, project = _state(request)
    form = TaskForm(request.POST, user=request.user)
    if form.is_valid():
        task = form.save(commit=False)
        task.user = request.user
        task.save()
        return _render_board(request, view, project)
    return _render_board(request, view, project, form=form)


@module_required(MODULE)
@require_POST
def task_toggle(request, pk):
    task = get_object_or_404(Task, pk=pk, user=request.user)
    task.toggle()
    view, project = _state(request)
    return _render_board(request, view, project)


@module_required(MODULE)
def task_edit(request, pk):
    task = get_object_or_404(Task, pk=pk, user=request.user)
    view, project = _state(request)

    if request.method == "POST":
        form = TaskEditForm(request.POST, instance=task, user=request.user)
        if form.is_valid():
            form.save()
            return _render_board(request, view, project)
        response = render(
            request,
            "todo/partials/task_edit.html",
            {"task": task, "form": form, "view": view, "project_param": project},
        )
        # klaidų atveju keičiam tik redagavimo eilutę, ne visą lentą
        response["HX-Retarget"] = f"#task-{task.pk}"
        response["HX-Reswap"] = "outerHTML"
        return response

    form = TaskEditForm(instance=task, user=request.user)
    return render(
        request,
        "todo/partials/task_edit.html",
        {"task": task, "form": form, "view": view, "project_param": project},
    )


@module_required(MODULE)
@require_POST
def task_delete(request, pk):
    get_object_or_404(Task, pk=pk, user=request.user).delete()
    view, project = _state(request)
    return _render_board(request, view, project)


@module_required(MODULE)
@require_POST
def task_reorder(request):
    """Gauna vienos grupės užduočių id nauja tvarka (order=3&order=1&...)."""
    ids = [int(x) for x in request.POST.getlist("order") if x.isdigit()]
    tasks = {t.pk: t for t in Task.objects.filter(user=request.user, pk__in=ids)}
    to_update = []
    for index, pk in enumerate(ids, start=1):
        task = tasks.get(pk)
        if task:
            task.position = index
            to_update.append(task)
    Task.objects.bulk_update(to_update, ["position"])
    return HttpResponse(status=204)  # DOM jau atnaujintas naršyklėje


@module_required(MODULE)
@require_POST
def project_create(request):
    view, project = _state(request)
    form = ProjectForm(request.POST, user=request.user)
    if form.is_valid():
        new_project = form.save(commit=False)
        new_project.user = request.user
        new_project.save()
        # iškart atidarom naują projektą
        return _render_board(request, "active", str(new_project.pk), push=True)
    return _render_board(request, view, project, project_form=form)


@module_required(MODULE)
@require_POST
def project_delete(request, pk):
    get_object_or_404(Project, pk=pk, user=request.user).delete()
    view, project = _state(request)
    if project == str(pk):
        project = ""
    return _render_board(request, view, project, push=True)
