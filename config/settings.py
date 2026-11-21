import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Aplinkos nustatymai (.env failas projekto šaknyje, NEįtraukiamas į git'ą).
# Kompiuteryje:  DJANGO_DEBUG=1
# Serveryje:     DJANGO_DEBUG=0, DJANGO_SECRET_KEY=...  (žr. DEPLOY.md, .env.example)
# Paprastas skaitytuvas – be papildomų bibliotekų. Tikri aplinkos kintamieji
# turi pirmenybę prieš .env reikšmes.
# ---------------------------------------------------------------------------
_env_file = BASE_DIR / ".env"
if _env_file.exists():
    for _line in _env_file.read_text(encoding="utf-8").splitlines():
        _line = _line.strip()
        if _line and not _line.startswith("#") and "=" in _line:
            _key, _value = _line.split("=", 1)
            os.environ.setdefault(_key.strip(), _value.strip().strip('"').strip("'"))


def env_bool(name, default=False):
    return os.environ.get(name, "1" if default else "0").strip().lower() in ("1", "true", "yes", "on")


def env_list(name, default):
    value = os.environ.get(name)
    return [x.strip() for x in value.split(",") if x.strip()] if value else default


# Saugi numatytoji reikšmė: jei niekas nenurodyta – DEBUG išjungtas
DEBUG = env_bool("DJANGO_DEBUG", default=False)

SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "django-insecure-tik-kurimui-ne-serveriui"
    else:
        raise ImproperlyConfigured(
            "Nenustatytas DJANGO_SECRET_KEY. Serveryje jį įrašykite į .env failą (žr. DEPLOY.md), "
            "o kompiuteryje .env faile nustatykite DJANGO_DEBUG=1."
        )

ALLOWED_HOSTS = env_list(
    "DJANGO_ALLOWED_HOSTS", ["127.0.0.1", "localhost", "donoras.pythonanywhere.com"]
)
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS", ["https://donoras.pythonanywhere.com"]
)

# Registracija tik su kvietimo kodu.
# DJANGO_REGISTRATION_CODE_REQUIRED=1 – kodas privalomas (numatytai įjungta);
# jei kodas privalomas, bet DJANGO_REGISTRATION_CODE tuščias – registracija uždaryta.
REGISTRATION_CODE_REQUIRED = env_bool("DJANGO_REGISTRATION_CODE_REQUIRED", default=True)
REGISTRATION_CODE = os.environ.get("DJANGO_REGISTRATION_CODE", "").strip()

# HTTPS ir saugūs slapukai – tik serveryje (DEBUG išjungtas)
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # HTTP -> HTTPS peradresavimą daro PythonAnywhere („Force HTTPS“ jungiklis)
    SECURE_SSL_REDIRECT = env_bool("DJANGO_SECURE_SSL_REDIRECT", default=False)
    # HSTS: įjunkite (pvz. 31536000), kai įsitikinsite, kad HTTPS veikia gerai
    SECURE_HSTS_SECONDS = int(os.environ.get("DJANGO_SECURE_HSTS_SECONDS", "0"))
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "DENY"

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Projekto programos
    "core",
    "accounts",
    "backup",
    # Moduliai
    "inventory",
    "todo",
    "bands",
    "storyteller",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.context_processors.modules",
                "accounts.context_processors.theme",
            ],
            "builtins": ["core.templatetags.icons", "core.templatetags.assets"],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",
        "OPTIONS": {
            # PythonAnywhere: SQLite failas tinklo diske, rašymas kartais lėtas.
            "timeout": 20,                    # laukti užrakto iki 20 s (numatytai 5 s)
            "transaction_mode": "IMMEDIATE",  # rašymo transakcija užsirakina iš karto – mažiau „database is locked“
        },
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "lt"
TIME_ZONE = "Europe/Vilnius"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
# Čia `python manage.py collectstatic` surenka visus statinius failus serveriui
STATIC_ROOT = BASE_DIR / "staticfiles"
# Atsarginis /static/ ir /media/ atidavimas per Django, kai DEBUG išjungtas, o serveris
# (PythonAnywhere „Static files“) jų neatiduoda. Išjungti: DJANGO_SERVE_FILES_FALLBACK=0
SERVE_FILES_FALLBACK = env_bool("DJANGO_SERVE_FILES_FALLBACK", default=True)

# Įkelti failai (nuotraukos)
MEDIA_URL = "media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "home"

# Android programa (Trusted Web Activity, žr. mobile_app/README.md).
# Iš šių duomenų generuojamas /.well-known/assetlinks.json – jei jie teisingi,
# programoje nerodoma naršyklės adreso juosta.
ANDROID_APP_PACKAGE = "com.pythonanywhere.donoras.megaprojektas"
ANDROID_APP_SHA256_FINGERPRINTS = [
    # mobile_app/android.keystore (alias „megaprojektas“) SHA-256 piršto atspaudas
    "94:07:08:DB:41:84:80:73:43:92:EE:FF:A8:D9:9D:41:7A:8C:19:FB:06:70:F6:02:22:12:7E:DA:2C:E7:05:EC",
]
