"""Anmelden, Abmelden, Passwort über Einladungslink setzen."""

from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.middleware.csrf import get_token

from . import invitations, lockout


class AuthError(Exception):
    pass


class TooManyAttempts(AuthError):
    pass


def csrf_token(request) -> str:
    return get_token(request)


def sign_in(request, username: str, password: str) -> dict:
    if lockout.is_locked(username):
        raise TooManyAttempts("Zu viele Fehlversuche. Bitte in 15 Minuten erneut versuchen.")
    user = authenticate(request, username=username, password=password)  # zählt Fehlversuche
    if not user:
        raise AuthError("Benutzername oder Passwort falsch")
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
    lockout.clear(user.username)
    login(request, user, backend=lockout.BACKEND)
    return {"username": user.username}
