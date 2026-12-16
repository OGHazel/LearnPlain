"""Anmelden, Abmelden, Passwort über Einladungslink setzen."""
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.middleware.csrf import get_token

from . import invitations


class AuthError(Exception):
    pass


class TooManyAttempts(AuthError):
    pass


# Gegen Durchprobieren: nach 5 Fehlversuchen ist das Konto 15 Minuten gesperrt.
# Gezählt wird pro Benutzername (hinter dem Next-Proxy sehen alle Anfragen gleich aus).
MAX_FAILS = 5
LOCK_SECONDS = 15 * 60


def _fail_key(username: str) -> str:
    return "login-fails:" + username.strip().lower()[:150]


def csrf_token(request) -> str:
    return get_token(request)


def sign_in(request, username: str, password: str) -> dict:
    key = _fail_key(username)
    if cache.get(key, 0) >= MAX_FAILS:
        raise TooManyAttempts("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen.")
    user = authenticate(request, username=username, password=password)
    if not user:
        cache.set(key, cache.get(key, 0) + 1, LOCK_SECONDS)
        raise AuthError("Benutzername oder Passwort falsch")
    cache.delete(key)
    login(request, user)
    return {"username": user.username}


def sign_out(request) -> None:
    logout(request)


def me(user) -> dict:
    return {"username": user.username, "is_staff": user.is_staff}


def check_link(uid: str, token: str) -> dict:
    user = invitations.user_from_token(uid, token)
    return {"valid": bool(user), "username": user.username if user else None}


def set_password(request, uid: str, token: str, password: str) -> dict:
    user = invitations.user_from_token(uid, token)
    if not user:
        raise AuthError("Der Link ist ungültig oder abgelaufen.")
    try:
        validate_password(password, user)
    except ValidationError as ex:
        raise AuthError(" ".join(ex.messages)) from ex
    user.set_password(password)
    user.save()
    cache.delete(_fail_key(user.username))
    login(request, user, backend="django.contrib.auth.backends.ModelBackend")
    return {"username": user.username}
