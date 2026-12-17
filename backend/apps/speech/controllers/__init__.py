"""Sprechen: Aussprache prüfen, Minimalpaar, freie Erkennung. Nur angemeldet, über den Backend-Proxy."""

import urllib.error

from ninja import File, Form, Router, UploadedFile
from ninja.errors import HttpError

from ..services import proxy

router = Router(tags=["speech"])


def _call(path: str, fields: dict, audio: UploadedFile) -> dict:
    for k, v in fields.items():
        if not v.strip() or len(v) > (proxy.MAX_TEXT if k == "text" else proxy.MAX_WORD):
            raise HttpError(422, "Text fehlt oder ist zu lang.")
    try:
        return proxy.forward(path, fields, audio)
    except proxy.TooLarge as ex:
        raise HttpError(413, "Die Aufnahme ist zu groß.") from ex
    except proxy.ServiceError as ex:
        raise HttpError(503 if ex.status >= 500 else 422, ex.detail) from ex
    except (urllib.error.URLError, OSError, ValueError) as ex:
        raise HttpError(503, proxy.DOWN) from ex


@router.get("/health")
def health(request):
    return proxy.health()


@router.post("/assess")
def assess(request, text: Form[str], audio: File[UploadedFile]):
    return _call("/api/assess", {"text": text}, audio)


@router.post("/pair")
def pair(request, a: Form[str], b: Form[str], audio: File[UploadedFile]):
    return _call("/api/pair", {"a": a, "b": b}, audio)


@router.post("/stt")
def stt(request, audio: File[UploadedFile]):
    return _call("/api/stt", {}, audio)
