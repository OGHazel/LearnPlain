"""Tagessitzung: starten oder fortsetzen, ansehen, Antwort geben."""

import urllib.error

from ninja import File, Form, Router, UploadedFile
from ninja.errors import HttpError

from ..schemas import AnswerIn, StartIn
from ..services import sessions, tasks

router = Router(tags=["learning"])


@router.post("/sessions")
def start(request, data: StartIn | None = None):
    data = data or StartIn()
    try:
        return sessions.public(
            sessions.start(
                request.user,
                data.kind,
                data.scenario,
                data.code,
                data.speak,
                data.lesson,
                data.words,
                data.scope,
                data.deck,
            )
        )
    except LookupError as ex:
        raise HttpError(404, "Nicht gefunden.") from ex
    except ValueError as ex:
        raise HttpError(422, str(ex)) from ex
    except sessions.Conflict as ex:
        raise HttpError(409, str(ex)) from ex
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


@router.post("/sessions/{sid}/speech")
def speech_answer(request, sid: int, index: Form[int], audio: File[UploadedFile]):
    """Aufnahme zu Papagei, Minimalpaar oder Wort sagen; bewertet auf dem Server über den Aussprache-Dienst."""
    from apps.speech.services import proxy

    try:
        return sessions.answer_speech(request.user, sid, index, audio)
    except LookupError as ex:
        raise HttpError(404, "Sitzung nicht gefunden") from ex
    except sessions.Conflict as ex:
        raise HttpError(409, str(ex)) from ex
    except tasks.BadAnswer as ex:
        raise HttpError(422, str(ex)) from ex
    except proxy.TooLarge as ex:
        raise HttpError(413, "Die Aufnahme ist zu groß.") from ex
    except proxy.ServiceError as ex:
        raise HttpError(503 if ex.status >= 500 else 422, ex.detail) from ex
    except (urllib.error.URLError, OSError, ValueError) as ex:
        raise HttpError(503, proxy.DOWN) from ex
