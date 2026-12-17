"""Tagessitzung: starten oder fortsetzen, ansehen, Antwort geben."""
from ninja import Router
from ninja.errors import HttpError

from ..schemas import AnswerIn
from ..services import sessions, tasks

router = Router(tags=["learning"])


@router.post("/sessions")
def start(request):
    try:
        return sessions.public(sessions.start(request.user))
    except sessions.NotPlaced as ex:
        raise HttpError(409, "Bitte zuerst die Einstufung machen.") from ex
    except sessions.AlreadyDone as ex:
        raise HttpError(409, "Für heute ist alles erledigt.") from ex


@router.get("/sessions/{sid}")
def show(request, sid: int):
    s = sessions.get(request.user, sid)
    if s is None:
        raise HttpError(404, "Sitzung nicht gefunden")
    return sessions.public(s)


@router.post("/sessions/{sid}/answers")
def answer(request, sid: int, data: AnswerIn):
    try:
        return sessions.answer(request.user, sid, data.index, data.answer)
    except LookupError as ex:
        raise HttpError(404, "Sitzung nicht gefunden") from ex
    except sessions.Conflict as ex:
        raise HttpError(409, str(ex)) from ex
    except tasks.BadAnswer as ex:
        raise HttpError(422, str(ex)) from ex
