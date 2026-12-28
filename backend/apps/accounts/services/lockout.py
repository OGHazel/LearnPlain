"""Login-Sperre gegen Durchprobieren von Passwörtern.

Nach MAX_FAILS Fehlversuchen ist ein Benutzername LOCK_SECONDS lang gesperrt. Die Prüfung
sitzt im Authentifizierungs-Backend und gilt damit für JEDEN Login: API (/api/auth/login)
und Django-Admin (/admin/login). Gezählt wird pro Benutzername, weil hinter dem Next-Proxy
alle Anfragen von derselben Adresse kommen.
"""

import hashlib

from django.contrib.auth.backends import ModelBackend
from django.core.cache import cache
from django.core.exceptions import PermissionDenied

MAX_FAILS = 5
LOCK_SECONDS = 15 * 60
BACKEND = "apps.accounts.services.lockout.LockoutModelBackend"


def _key(username: str) -> str:
    # als Hash: Namen dürfen Leerzeichen und Umlaute enthalten und beliebig lang sein, Cache-Schlüssel nicht
    return "login-fails:" + hashlib.sha256((username or "").strip().lower().encode()).hexdigest()


def is_locked(username: str) -> bool:
    return cache.get(_key(username), 0) >= MAX_FAILS


def record_failure(username: str) -> None:
    key = _key(username)
    cache.set(key, cache.get(key, 0) + 1, LOCK_SECONDS)


def clear(username: str) -> None:
    cache.delete(_key(username))


class LockoutModelBackend(ModelBackend):
    def authenticate(self, request, username=None, password=None, **kwargs):
        if username is None:
            username = kwargs.get("username")
        if username is not None and is_locked(username):
            raise PermissionDenied  # Django bricht die Anmeldung ab und meldet „fehlgeschlagen“
        user = super().authenticate(request, username=username, password=password, **kwargs)
        if username is not None:
            clear(username) if user else record_failure(username)
        return user
