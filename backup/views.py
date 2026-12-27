import os
import sqlite3
import tempfile

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, HttpResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .exporter import build_sqlite, build_zip, summary
from .forms import ImportForm
from .importer import Importer, ImportError_

DB_BROWSER_URL = "https://sqlitebrowser.org/dl/"


def _filename(user, suffix):
    return f"megaprojektas-{user.get_username()}-{timezone.localdate():%Y-%m-%d}{suffix}"


@login_required
def index(request):
    form = ImportForm()
    if request.method == "POST":
        form = ImportForm(request.POST, request.FILES)
        if form.is_valid():
            result = _run_import(request, form)
            if result:
                return redirect("backup:index")
    return render(
        request,
        "backup/index.html",
        {"form": form, "summary": summary(request.user), "db_browser_url": DB_BROWSER_URL},
    )


def _run_import(request, form):
    # sqlite3 reikia tikro failo kelio – įkeltą failą įrašom į laikiną failą
    tmp = tempfile.NamedTemporaryFile(delete=False, suffix=".sqlite")
    try:
        for chunk in form.cleaned_data["db_file"].chunks():
            tmp.write(chunk)
        tmp.close()
        importer = Importer(
            request.user,
            tmp.name,
            zip_file=form.cleaned_data.get("files_zip"),
            replace=form.cleaned_data["mode"] == ImportForm.MODE_REPLACE,
        ).run()
    except ImportError_ as e:
        messages.error(request, f"Importas nepavyko: {e}")
        return False
    except sqlite3.DatabaseError as e:
        messages.error(request, f"Importas nepavyko – sugadinta arba netinkama duomenų bazė ({e}).")
        return False
    finally:
        tmp.close()
        if os.path.exists(tmp.name):
            os.remove(tmp.name)

    s = importer.stats
    messages.success(
        request,
        f"Importuota: {s['locations']} vietų, {s['items']} daiktų, {s['bands']} grupių, "
        f"{s['songs']} dainų, {s['albums']} albumų, {s['setlists']} setlistų, "
        f"{s['stories']} istorijų, {s['listeners']} žmonių, {s['tellings']} papasakojimų, {s['files']} failų.",
    )
    for original, new in importer.renamed_bands:
        messages.info(request, f"Grupė „{original}“ jau buvo, todėl importuota kaip „{new}“.")
    if importer.changed_item_ids:
        messages.warning(
            request,
            f"Daiktų, gavusių naują ID (senas jau užimtas): {importer.changed_item_ids}. "
            "Jų lipdukų numeriai nebeatitinka.",
        )
    if importer.missing_files:
        messages.warning(
            request,
            f"Nerasta failų: {len(importer.missing_files)}. "
            + ("Pridėkite failų ZIP archyvą, jei norite importuoti ir nuotraukas bei garso failus."
               if not form.cleaned_data.get("files_zip")
               else "Jų nebuvo pateiktame ZIP archyve."),
        )
    return True


@login_required
@require_POST
def export_db(request):
    fd, path = tempfile.mkstemp(suffix=".sqlite")
    os.close(fd)
    os.remove(path)  # sqlite pats susikurs naują failą
    try:
        build_sqlite(request.user, path)
        with open(path, "rb") as f:
            data = f.read()
    finally:
        if os.path.exists(path):
            os.remove(path)
    response = HttpResponse(data, content_type="application/vnd.sqlite3")
    response["Content-Disposition"] = f'attachment; filename="{_filename(request.user, ".sqlite")}"'
    return response


@login_required
@require_POST
def export_files(request):
    tmp = tempfile.TemporaryFile()  # ištrinamas automatiškai uždarius
    build_zip(request.user, tmp)
    tmp.seek(0)
    return FileResponse(
        tmp,
        as_attachment=True,
        filename=_filename(request.user, "-failai.zip"),
        content_type="application/zip",
    )
