"""{% asset "css/app.css" %} – statinio failo URL su versija (?v=<keitimo laikas>).

Service worker (core/pwa.py) /static/ failus ima iš talpyklos pagal pilną URL,
todėl pakeitus failą reikia naujo URL – kitaip naršyklė rodytų seną versiją.
Žymė registruota kaip builtin (config/settings.py), {% load %} nereikia.
"""
import os

from django import template
from django.contrib.staticfiles import finders
from django.contrib.staticfiles.storage import staticfiles_storage
from django.templatetags.static import static

register = template.Library()


def _mtime(path):
    full = finders.find(path)
    if not full:
        try:
            full = staticfiles_storage.path(path)
        except Exception:
            return None
    try:
        return int(os.path.getmtime(full))
    except (TypeError, OSError):
        return None


@register.simple_tag
def asset(path):
    url = static(path)
    version = _mtime(path)
    return f"{url}?v={version}" if version else url
