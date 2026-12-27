"""python manage.py deploy_info – parodo, ką įrašyti PythonAnywhere „Web“ skiltyje,
ir patikrina, ar statiniai failai surinkti (collectstatic)."""
import sys
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Parodo serverio kelius (Source code, Static files) ir patikrina statinius failus."

    def handle(self, *args, **options):
        ok, warn = self.style.SUCCESS, self.style.WARNING
        base = Path(settings.BASE_DIR).resolve()
        static_root = Path(settings.STATIC_ROOT).resolve()
        media_root = Path(settings.MEDIA_ROOT).resolve()
        venv = Path(sys.prefix).resolve()

        self.stdout.write("\n=== PythonAnywhere → Web ===")
        self.stdout.write(f"Source code:  {base}")
        self.stdout.write(f"Virtualenv:   {venv}")
        self.stdout.write("Static files:")
        self.stdout.write(f"  URL /{settings.STATIC_URL.strip('/')}/  →  Directory {static_root}")
        self.stdout.write(f"  URL /{settings.MEDIA_URL.strip('/')}/  →  Directory {media_root}")
        self.stdout.write("Pakeitus – spauskite „Reload“.\n")

        self.stdout.write("=== Patikrinimas ===")
        self.stdout.write(f"DEBUG = {settings.DEBUG}")
        if not static_root.is_dir():
            self.stdout.write(warn(f"✗ Aplanko {static_root} nėra – paleiskite: python manage.py collectstatic --noinput"))
        else:
            count = sum(1 for p in static_root.rglob("*") if p.is_file())
            self.stdout.write(ok(f"✓ {static_root} – {count} failų"))
            for rel in ("admin/css/base.css", "css/app.css"):
                path = static_root / rel
                if path.is_file():
                    self.stdout.write(ok(f"✓ {rel}"))
                else:
                    self.stdout.write(warn(f"✗ Trūksta {rel} – paleiskite collectstatic iš naujo"))
        self.stdout.write(
            "\nPatikrinkite naršyklėje: https://donoras.pythonanywhere.com/static/admin/css/base.css\n"
            "Turi rodyti CSS tekstą, ne 404 klaidą.\n"
        )
