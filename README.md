# Megaprojektas

Django + SQLite + Bootstrap 5 + htmx.

## Paleidimas (PyCharm terminale, Windows)

```
.venv\Scripts\activate
pip install -r requirements.txt
python manage.py makemigrations
python manage.py migrate
python manage.py createsuperuser   # nebūtina, admin'ui
python manage.py runserver
```

Atidaryti http://127.0.0.1:8000/

## Struktūra

| Programa | Paskirtis |
|---|---|
| `config/` | nustatymai, pagrindiniai URL |
| `accounts/` | registracija, prisijungimas, atsijungimas |
| `core/` | modulių sistema: registras (`core/modules.py`), `UserModule` modelis, valdymo puslapis, `@module_required` dekoratorius |
| `inventory/` | 📦 daiktų inventorizacijos modulis |
| `todo/` | ✅ užduočių sąrašo modulis |
| `bands/` | 🎸 muzikos grupių administravimo modulis |

## Modulių sistema

- Visi galimi moduliai aprašyti `core/modules.py` sąraše `MODULES`.
- Ar modulis įjungtas vartotojui – saugoma `core.UserModule` (user + key + enabled).
- Modulio rodiniai saugomi dekoratoriumi `@module_required("raktas")` – neįjungus nukreipia į modulių puslapį.
- Įjungimas/išjungimas vyksta per htmx (`hx-post`): atnaujinama kortelė ir meniu (out-of-band swap), be puslapio perkrovimo.
- Įjungti moduliai automatiškai rodomi viršutiniame meniu (context processor `core.context_processors.modules`).

### Naujas modulis
1. `python manage.py startapp pavadinimas`
2. Įtraukti į `INSTALLED_APPS` ir `config/urls.py`
3. Pridėti `Module(...)` įrašą į `core/modules.py`
4. Rodinius pažymėti `@module_required("pavadinimas")`
