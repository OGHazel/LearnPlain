"""Zentrale API. Jedes Modul bringt seine Controller als Router mit; hier werden sie nur eingehängt."""

from ninja import NinjaAPI
from ninja.security import django_auth

from apps.accounts.controllers import router as accounts
from apps.content.controllers import router as content
from apps.games.controllers import router as games
from apps.learning.controllers import router as learning
from apps.progress.controllers import router as progress
from apps.speech.controllers import router as speech
from apps.story.controllers import router as story

api = NinjaAPI(title="Lernapp Spanisch", version="1", auth=django_auth)


@api.get("/health", auth=None, tags=["system"])
def health(request):
    return {"ok": True}


api.add_router("/auth", accounts)
api.add_router("/content", content)
api.add_router("/learning", learning)
api.add_router("/games", games)
api.add_router("/progress", progress)
api.add_router("/story", story)
api.add_router("/speech", speech)
