"""Modulių registras.

Naujas modulis pridedamas taip:
1. sukuriama Django programa (pvz. `python manage.py startapp naujas`),
2. įtraukiama į INSTALLED_APPS ir config/urls.py,
3. čia, į MODULES sąrašą, pridedamas Module įrašas.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class Module:
    key: str          # unikalus raktas, saugomas DB
    name: str         # rodomas pavadinimas
    description: str  # trumpas aprašymas
    icon: str         # emoji ikona (be papildomų bibliotekų)
    url_name: str     # pagrindinio modulio puslapio URL vardas


MODULES = [
    Module(
        key="inventory",
        name="Daiktų inventorizacija",
        description="Daiktai, vietos, daiktai daiktuose ir nuotraukos.",
        icon="📦",
        url_name="inventory:index",
    ),
    Module(
        key="todo",
        name="Užduočių sąrašas",
        description="Užduotys su projektais, terminais ir prioritetais.",
        icon="✅",
        url_name="todo:index",
    ),
    Module(
        key="bands",
        name="Muzikos grupės",
        description="Grupės, dainos, albumai ir setlistai koncertams.",
        icon="🎸",
        url_name="bands:index",
    ),
    Module(
        key="storyteller",
        name="Pasakotojas",
        description="Istorijos ir žmonės, kuriems jas nori papasakoti.",
        icon="📖",
        url_name="storyteller:index",
    ),
]

MODULES_BY_KEY = {m.key: m for m in MODULES}


def get_module(key):
    return MODULES_BY_KEY.get(key)


def enabled_keys(user):
    """Grąžina vartotojo įjungtų modulių raktų aibę."""
    if not user.is_authenticated:
        return set()
    from .models import UserModule

    return set(
        UserModule.objects.filter(user=user, enabled=True).values_list("key", flat=True)
    )


def enabled_modules(user):
    keys = enabled_keys(user)
    return [m for m in MODULES if m.key in keys]
