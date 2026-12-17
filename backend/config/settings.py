"""Einstellungen. Normale Werte kommen aus Umgebungsvariablen (.env), Geheimnisse
(DB-Passwort, Secret Key, SMTP-Passwort) aus Docker Secrets, siehe config/secrets.py."""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

from .secrets import read_secret

BASE_DIR = Path(__file__).resolve().parent.parent
env = os.environ.get

# DEBUG ist ohne Angabe an (Entwicklung). Im Betrieb DJANGO_DEBUG=0 setzen: dann müssen
# Secret Key und DB-Passwort als Secret vorhanden sein, sonst startet das Backend nicht.
DEBUG = env("DJANGO_DEBUG", "1") == "1"
DEV_SECRET_KEY = "nur-fuer-entwicklung"  # noqa: S105 (nur Entwicklung; im Betrieb verhindert die Sperre unten den Start)
SECRET_KEY = read_secret("DJANGO_SECRET_KEY", DEV_SECRET_KEY, required=not DEBUG)
if not DEBUG and len(SECRET_KEY) < 40:
    raise ImproperlyConfigured(
        "Secret Key zu kurz: scripts/setup-secrets.sh ausführen (legt secrets/django_secret_key an)."
    )
ALLOWED_HOSTS = env("DJANGO_ALLOWED_HOSTS", "*").split(",")
CSRF_TRUSTED_ORIGINS = env("DJANGO_CSRF_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000").split(",")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Module der Lernapp
    "apps.accounts",
    "apps.content",
    "apps.learning",
    "apps.games",
    "apps.progress",
    "apps.story",
    "apps.speech",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]

ROOT_URLCONF = "config.urls"
TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ]
        },
    }
]
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": env("POSTGRES_DB", "lernapp"),
        "USER": env("POSTGRES_USER", "lernapp"),
        "PASSWORD": read_secret("POSTGRES_PASSWORD", "lernapp", required=not DEBUG),
        "HOST": env("POSTGRES_HOST", "localhost"),
        "PORT": env("POSTGRES_PORT", "5432"),
        "CONN_MAX_AGE": 60,
    }
}

# Cache: eine Tabelle in PostgreSQL. Statische Inhalte liegen zusätzlich im Prozessspeicher
# (apps.content.services), Audio als fertige Dateien auf der Platte.
CACHES = {
    "default": {
        "BACKEND": "django.core.cache.backends.db.DatabaseCache",
        "LOCATION": "app_cache",
        "TIMEOUT": 300,
    }
}

LANGUAGE_CODE = "de-de"
TIME_ZONE = "Europe/Berlin"
USE_I18N = True
USE_TZ = True

STATIC_URL = "/django-static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

SESSION_COOKIE_AGE = 60 * 60 * 24 * 60  # 60 Tage angemeldet bleiben
CSRF_COOKIE_HTTPONLY = False  # das Frontend liest den Token für den Header

CONTENT_DIR = Path(env("CONTENT_DIR", BASE_DIR.parent / "content"))
AUDIO_DIR = Path(env("AUDIO_DIR", BASE_DIR.parent / "audio"))
VOICES_DIR = Path(env("VOICES_DIR", BASE_DIR.parent / "voices"))
TTS_ENGINE = env("TTS_ENGINE", "piper")

# Spiele, die das Frontend schon kann. Neues Spiel: View-Komponente bauen, Rundenaufbau in
# apps/games/services/round_builder.py ergänzen, hier eintragen.
PLAYABLE_GAMES = ["artikel_swipe", "ff_falle", "satzpuzzle"]

# ---- Konten: nur der Admin legt Nutzer an. Einladungen und Passwort-Links per SMTP.
# Passwörter speichert PostgreSQL nur als Argon2-Hash. Ältere PBKDF2-Hashes bleiben gültig und
# werden beim nächsten Login automatisch auf Argon2 umgestellt.
AUTHENTICATION_BACKENDS = ["apps.accounts.services.lockout.LockoutModelBackend"]  # mit Login-Sperre
PASSWORD_HASHERS = [
    "django.contrib.auth.hashers.Argon2PasswordHasher",
    "django.contrib.auth.hashers.PBKDF2PasswordHasher",
]
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
PASSWORD_RESET_TIMEOUT = 60 * 60 * 24 * 7  # Einladungslinks gelten 7 Tage
APP_BASE_URL = env("APP_BASE_URL", "http://localhost:3000").rstrip("/")

EMAIL_HOST = env("EMAIL_HOST", "")
EMAIL_PORT = int(env("EMAIL_PORT", "587"))
EMAIL_HOST_USER = env("EMAIL_HOST_USER", "")
EMAIL_HOST_PASSWORD = read_secret("EMAIL_HOST_PASSWORD", "")
EMAIL_USE_TLS = env("EMAIL_USE_TLS", "1") == "1"
EMAIL_USE_SSL = env("EMAIL_USE_SSL", "0") == "1"
EMAIL_TIMEOUT = 15
DEFAULT_FROM_EMAIL = env("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER or "lernapp@localhost")
# Ohne SMTP-Server landen Mails im Log; der Admin sieht den Link dann direkt in der Oberfläche.
EMAIL_BACKEND = (
    "django.core.mail.backends.smtp.EmailBackend" if EMAIL_HOST else "django.core.mail.backends.console.EmailBackend"
)
