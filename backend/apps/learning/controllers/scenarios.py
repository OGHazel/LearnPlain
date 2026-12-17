"""Szenarien: Liste mit Fortschritt und Wort-Bereitschaft, Einzelansicht mit fehlenden Wörtern."""

from ninja import Router
from ninja.errors import HttpError

from ..services import scenarios

router = Router(tags=["learning"])


@router.get("/scenarios")
def list_scenarios(request):
    return scenarios.list_for(request.user)


@router.get("/scenarios/{sid}")
def show(request, sid: str):
    d = scenarios.detail(request.user, sid[:24])
    if d is None:
        raise HttpError(404, "Szenario nicht gefunden.")
    return d
