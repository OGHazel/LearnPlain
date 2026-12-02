"""Zentrale API: jedes Modul hängt seinen eigenen Router ein."""
from django.contrib.auth import authenticate, login, logout
from django.middleware.csrf import get_token
from ninja import NinjaAPI, Schema
from ninja.security import django_auth

from apps.accounts.api import router as accounts_router
from apps.content.api import router as content_router
from apps.games.api import router as games_router
from apps.learning.api import router as learning_router
from apps.progress.api import router as progress_router

api = NinjaAPI(title="Lernapp Spanisch", version="1", auth=django_auth)


class LoginIn(Schema):
    username: str
    password: str


@api.get("/auth/csrf", auth=None, tags=["auth"])
def csrf(request):
    return {"csrftoken": get_token(request)}


@api.post("/auth/login", auth=None, tags=["auth"])
def do_login(request, data: LoginIn):
    user = authenticate(request, username=data.username, password=data.password)
    if not user:
        return api.create_response(request, {"detail": "Benutzername oder Passwort falsch"}, status=401)
    login(request, user)
    return {"username": user.username}


@api.post("/auth/logout", tags=["auth"])
def do_logout(request):
    logout(request)
    return {"ok": True}


@api.get("/auth/me", tags=["auth"])
def me(request):
    return {"username": request.user.username, "is_staff": request.user.is_staff}


@api.get("/health", auth=None, tags=["system"])
def health(request):
    return {"ok": True}


api.add_router("/auth", accounts_router)
api.add_router("/content", content_router)
api.add_router("/learning", learning_router)
api.add_router("/games", games_router)
api.add_router("/progress", progress_router)
