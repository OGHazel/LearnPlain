"""Weiterleitung an den Aussprache-Dienst. Der Dienst ist nur im internen Docker-Netz erreichbar;
Browser sprechen ausschließlich mit dem Backend (Login, Größenlimit, keine offene CORS-Freigabe)."""

import json
import os
import urllib.error
import urllib.request
import uuid

SPEECH_URL = os.environ.get("SPEECH_URL", "http://speech:8001").rstrip("/")
if not SPEECH_URL.startswith(("http://", "https://")):
    raise RuntimeError("SPEECH_URL muss mit http:// oder https:// beginnen")
MAX_AUDIO_BYTES = 2 * 1024 * 1024  # gut 60 s WAV mit 16 kHz mono; Aufnahmen sind wenige Sekunden
MAX_TEXT = 240
MAX_WORD = 40
TIMEOUT_S = 30
DOWN = "Der Sprachdienst ist gerade nicht erreichbar."


class TooLarge(Exception):
    pass


class ServiceError(Exception):
    def __init__(self, status: int, detail: str):
        super().__init__(detail)
        self.status, self.detail = status, detail


def _multipart(fields: dict, files: dict) -> tuple[bytes, str]:
    boundary = uuid.uuid4().hex
    out = []
    for k, v in fields.items():
        out.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
    for k, (name, data) in files.items():
        out.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{name}"\r\n'
            f"Content-Type: audio/wav\r\n\r\n".encode()
            + data
            + b"\r\n"
        )
    out.append(f"--{boundary}--\r\n".encode())
    return b"".join(out), f"multipart/form-data; boundary={boundary}"


def _open(req) -> dict:
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as r:  # noqa: S310 (feste interne URL)
            return json.loads(r.read())
    except urllib.error.HTTPError as ex:
        try:
            detail = json.loads(ex.read()).get("detail") or DOWN
        except ValueError:
            detail = DOWN
        raise ServiceError(ex.code, str(detail)) from ex


def _request(path: str, **kw) -> urllib.request.Request:
    # Schema ist beim Laden geprüft (nur http/https), der Pfad kommt aus diesem Modul
    return urllib.request.Request(SPEECH_URL + path, **kw)  # noqa: S310


def _send(path: str, fields: dict, files: dict) -> dict:
    body, ctype = _multipart(fields, files)
    return _open(_request(path, data=body, headers={"Content-Type": ctype}, method="POST"))


def _get(path: str) -> dict:
    return _open(_request(path))


def read_audio(f) -> tuple[str, bytes]:
    if f.size > MAX_AUDIO_BYTES:
        raise TooLarge()
    return "rec.wav", f.read(MAX_AUDIO_BYTES + 1)


def forward(path: str, fields: dict, audio) -> dict:
    return _send(path, fields, {"audio": read_audio(audio)})


def health() -> dict:
    try:
        h = _get("/api/health")
    except (urllib.error.URLError, OSError, ServiceError, ValueError):
        return {"available": False, "assess": False, "stt": False}
    return {"available": True, "assess": h.get("phon") == "bereit", "stt": bool(h.get("stt"))}
