"""Įkeltų failų (MEDIA) pateikimas kūrimo režimui su HTTP Range palaikymu.

Django standartinis `static()` neatsako į Range užklausas, todėl naršyklės
grotuvas negali peršokti į kitą dainos vietą. Šis rodinys atiduoda prašomą
failo dalį (206 Partial Content). Produkcijoje failus turi atiduoti web
serveris (nginx/Apache), kurie Range palaiko patys.
"""
import mimetypes
import os
import re

from django.conf import settings
from django.core.exceptions import SuspiciousFileOperation
from django.http import FileResponse, Http404, HttpResponse, StreamingHttpResponse
from django.utils._os import safe_join

# Windows registras kartais grąžina netikslius MIME tipus – nurodom patys
for _type, _ext in [
    ("audio/mpeg", ".mp3"),
    ("audio/wav", ".wav"),
    ("audio/ogg", ".ogg"),
    ("audio/ogg", ".oga"),
    ("audio/ogg", ".opus"),
    ("audio/mp4", ".m4a"),
    ("audio/aac", ".aac"),
    ("audio/flac", ".flac"),
    ("audio/webm", ".webm"),
    ("image/webp", ".webp"),
]:
    mimetypes.add_type(_type, _ext)

RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)")
CHUNK = 64 * 1024


def _file_part(path, start, length):
    with open(path, "rb") as f:
        f.seek(start)
        remaining = length
        while remaining > 0:
            data = f.read(min(CHUNK, remaining))
            if not data:
                break
            remaining -= len(data)
            yield data


def serve_media(request, path):
    try:
        full_path = safe_join(settings.MEDIA_ROOT, path)
    except SuspiciousFileOperation:
        raise Http404
    if not os.path.isfile(full_path):
        raise Http404

    size = os.path.getsize(full_path)
    content_type = mimetypes.guess_type(full_path)[0] or "application/octet-stream"

    match = RANGE_RE.fullmatch(request.headers.get("Range", "").strip())
    if match and any(match.groups()):
        start_s, end_s = match.groups()
        if start_s:
            start = int(start_s)
            end = min(int(end_s), size - 1) if end_s else size - 1
        else:  # „bytes=-500“ – paskutiniai 500 baitų
            start = max(size - int(end_s), 0)
            end = size - 1

        if start >= size or start > end:
            response = HttpResponse(status=416)
            response["Content-Range"] = f"bytes */{size}"
            return response

        length = end - start + 1
        response = StreamingHttpResponse(
            _file_part(full_path, start, length), status=206, content_type=content_type
        )
        response["Content-Length"] = str(length)
        response["Content-Range"] = f"bytes {start}-{end}/{size}"
    else:
        response = FileResponse(open(full_path, "rb"), content_type=content_type)

    response["Accept-Ranges"] = "bytes"
    return response
