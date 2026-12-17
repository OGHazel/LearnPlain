"""Aussprache-Dienst nur über das Backend: mit Login, Größenlimit und sauberer Meldung, wenn der Dienst fehlt.
Der Dienst selbst wird hier simuliert (keine Modelle in den Tests)."""

import io
import urllib.error

import pytest

from apps.speech.services import proxy

WAV = b"RIFF" + b"\0" * 2000


@pytest.fixture
def sent(monkeypatch):
    """Fängt ab, was an den Dienst ginge, und antwortet wie er."""
    calls = []

    def fake(path, fields, files):
        calls.append({"path": path, "fields": fields, "files": {k: v[1] for k, v in files.items()}})
        return {"ok": True, "path": path}

    monkeypatch.setattr(proxy, "_send", fake)
    return calls


def upload(client, url, data):
    return client.post(url, data)  # multipart wie im Browser (FormData), CSRF-Header sitzt im Client


def audio(size=len(WAV)):
    f = io.BytesIO(WAV[:4] + b"\0" * (size - 4))
    f.name = "rec.wav"
    return f


def test_assess_forwards_text_and_audio(client, sent):
    r = upload(client, "/api/speech/assess", {"text": "Hola, ¿qué tal?", "audio": audio()})
    assert r.status_code == 200, r.content
    assert r.json() == {"ok": True, "path": "/api/assess"}
    assert sent[0]["fields"] == {"text": "Hola, ¿qué tal?"} and len(sent[0]["files"]["audio"]) == len(WAV)


def test_pair_and_stt_forward(client, sent):
    assert upload(client, "/api/speech/pair", {"a": "pero", "b": "perro", "audio": audio()}).status_code == 200
    assert upload(client, "/api/speech/stt", {"audio": audio()}).status_code == 200
    assert [c["path"] for c in sent] == ["/api/pair", "/api/stt"]


def test_needs_login(db, sent):
    from django.test import Client

    r = Client().post("/api/speech/assess", {"text": "hola", "audio": audio()})
    assert r.status_code == 401 and not sent


def test_large_upload_rejected_before_forwarding(client, sent):
    r = upload(client, "/api/speech/stt", {"audio": audio(proxy.MAX_AUDIO_BYTES + 1)})
    assert r.status_code == 413 and not sent


def test_long_text_rejected(client, sent):
    r = upload(client, "/api/speech/assess", {"text": "a" * 241, "audio": audio()})
    assert r.status_code == 422 and not sent


def test_service_down_gives_503(client, monkeypatch):
    def down(*_):
        raise urllib.error.URLError("connection refused")

    monkeypatch.setattr(proxy, "_send", down)
    r = upload(client, "/api/speech/stt", {"audio": audio()})
    assert r.status_code == 503 and "Sprachdienst" in r.json()["detail"]


def test_service_error_is_passed_on_readably(client, monkeypatch):
    def busy(*_):
        raise proxy.ServiceError(503, "Das Lautmodell lädt noch.")

    monkeypatch.setattr(proxy, "_send", busy)
    r = upload(client, "/api/speech/assess", {"text": "hola", "audio": audio()})
    assert r.status_code == 503 and r.json()["detail"] == "Das Lautmodell lädt noch."


def test_health_reports_availability(client, monkeypatch):
    monkeypatch.setattr(proxy, "_get", lambda path: {"ok": True, "phon": "bereit", "stt": True})
    assert client.get("/api/speech/health").json() == {"available": True, "assess": True, "stt": True}

    def down(path):
        raise urllib.error.URLError("weg")

    monkeypatch.setattr(proxy, "_get", down)
    assert client.get("/api/speech/health").json() == {"available": False, "assess": False, "stt": False}


def test_multipart_really_arrives(monkeypatch):
    """Echter HTTP-Weg ohne Simulation: Ein Mini-Server nimmt den Body auseinander."""
    import email.parser
    import http.server
    import json as _json
    import threading

    got = {}

    class H(http.server.BaseHTTPRequestHandler):
        def do_POST(self):
            body = self.rfile.read(int(self.headers["Content-Length"]))
            msg = email.parser.BytesParser().parsebytes(
                f"Content-Type: {self.headers['Content-Type']}\r\n\r\n".encode() + body
            )
            for part in msg.get_payload():
                got[part.get_param("name", header="content-disposition")] = part.get_payload(decode=True)
            out = _json.dumps({"ok": True}).encode()
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(out)))
            self.end_headers()
            self.wfile.write(out)

        def log_message(self, *a):
            pass

    srv = http.server.HTTPServer(("127.0.0.1", 0), H)
    threading.Thread(target=srv.handle_request, daemon=True).start()
    monkeypatch.setattr(proxy, "SPEECH_URL", f"http://127.0.0.1:{srv.server_port}")
    assert proxy._send("/api/assess", {"text": "¿Qué tal?"}, {"audio": ("rec.wav", WAV)}) == {"ok": True}
    assert got == {"text": "¿Qué tal?".encode(), "audio": WAV}
    srv.server_close()
