"""Zentrale API. Jedes Modul bringt seine Controller als Router mit; hier werden sie nur eingehängt."""

from ninja import NinjaAPI
from ninja.security import django_auth

from apps.accounts.controllers import router as accounts
from apps.content.controllers import router as content
from apps.content.services import catalog
from apps.games.controllers import router as games
from apps.learning.controllers import router as learning
from apps.progress.controllers import router as progress
from apps.speech.controllers import router as speech
from apps.story.controllers import router as story

from .parser import SafeTextParser
from .version import VERSION

api = NinjaAPI(title="Lernapp Spanisch", version=VERSION, auth=django_auth, parser=SafeTextParser())


@api.get("/health", auth=None, tags=["system"])
def health(request):
    return {"ok": True}


@api.get("/version", auth=None, tags=["system"])
def version(request):
    """Laufende Version und Zeitpunkt des letzten Inhaltsimports („Was läuft hier eigentlich?“)."""
    return {"version": VERSION, "content": catalog.imported_at()}


api.add_router("/auth", accounts)
api.add_router("/content", content)
api.add_router("/learning", learning)
api.add_router("/games", games)
api.add_router("/progress", progress)
api.add_router("/story", story)
api.add_router("/speech", speech)
