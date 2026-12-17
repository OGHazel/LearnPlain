"""Sprechen in der Sitzung: Papagei (nachsprechen), Minimalpaar-Duell, Wort sagen, Diktat als Ersatz ohne
Mikrofon. Die Aufnahme geht an den Server, der den Aussprache-Dienst selbst fragt und selbst bewertet; ein
Client kann kein Prüfergebnis einschleusen. Ohne Dienst hilft die Spracherkennung des Browsers (Transkript)."""
import io
from datetime import date

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import LearnerProfile, LearnSession, SoundStat
from apps.learning.services import clock
from apps.speech.services import proxy

from .conftest import post
from .test_session import answer, solve

DAY = date(2026, 3, 2)
WAV = b"RIFF" + b"\0" * 2000


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


@pytest.fixture
def user(client):
    u = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=u, placed_on=DAY)
    return u


@pytest.fixture
def service(monkeypatch):
    """Simulierter Aussprache-Dienst: Antwort je Pfad einstellbar."""
    replies = {}

    def fake(path, fields, files):
        r = replies[path]
        return r(fields) if callable(r) else r
    monkeypatch.setattr(proxy, "_send", fake)
    return replies


def start(client, speak):
    r = post(client, "/api/learning/sessions", {"speak": speak})
    assert r.status_code == 200, r.content
    return r.json()


def index_of(sid, typ):
    return next(k for k, t in enumerate(LearnSession.objects.get(id=sid).tasks) if t["type"] == typ)


def go_to(client, s, typ):
    i = index_of(s["id"], typ)
    for k in range(s["pos"], i):
        solve(client, s["id"], k)
    return i


def record(client, sid, i):
    f = io.BytesIO(WAV)
    f.name = "rec.wav"
    return client.post(f"/api/learning/sessions/{sid}/speech", {"index": i, "audio": f})


# ---------- Inhalt und Aufbau ----------

def test_speech_content_imported(db):
    sp = catalog.speech()
    assert "rr" in sp["sounds"] and len(sp["pairs"]) >= 10
    assert all(p["s"] in sp["sounds"] for p in sp["pairs"])
    assert len(catalog.lesson("L01")["parrot"]) == 3


def test_session_with_microphone_has_speaking_tasks(client, user):
    s = start(client, speak=True)
    types = [t["type"] for t in s["tasks"]]
    assert "parrot" in types and "pair" in types and "dict" not in types
    par = s["tasks"][types.index("parrot")]["item"]
    assert par["es"] and par["de"]                   # nachsprechen: Satz ist sichtbar
    pair = s["tasks"][types.index("pair")]["item"]
    assert pair["say"] in (pair["a"]["es"], pair["b"]["es"]) and "target" not in pair


def test_session_without_microphone_gets_dictation_instead(client, user):
    s = start(client, speak=False)
    types = [t["type"] for t in s["tasks"]]
    assert "dict" in types and not {"parrot", "pair", "vsay"} & set(types)


# ---------- Papagei ----------

def assess(score, checked=("vok", "rr"), issues=()):
    return {"score": score, "words": [{"w": "x", "score": score / 100, "status": "g"}], "checked": list(checked),
            "issues": [{"id": i, "word": "x", "g": "rr", "exp": "r", "got": "ʁ"} for i in issues], "notes": []}


def test_parrot_graded_by_server_and_sounds_counted(client, user, service):
    s = start(client, speak=True)
    i = go_to(client, s, "parrot")
    es = LearnSession.objects.get(id=s["id"]).tasks[i]["item"]["es"]
    seen = []
    service["/api/assess"] = lambda f: seen.append(f["text"]) or assess(88, issues=["rr"])
    r = record(client, s["id"], i)
    assert r.status_code == 200, r.content
    r = r.json()
    assert r["ok"] is True and r["done"] is True and r["feedback"]["score"] == 88
    assert seen == [es]                              # der Server schickt den Satz aus der Aufgabe, nicht vom Client
    stats = {x.sound: (x.n, x.ok) for x in SoundStat.objects.filter(user=user)}
    assert stats == {"vok": (1, 1), "rr": (1, 0)}


def test_parrot_low_score_allows_retry(client, user, service):
    s = start(client, speak=True)
    i = go_to(client, s, "parrot")
    service["/api/assess"] = assess(40)
    r = record(client, s["id"], i).json()
    assert r["ok"] is False and r["done"] is False
    service["/api/assess"] = assess(90)
    assert record(client, s["id"], i).json()["done"] is True


def test_client_cannot_inject_a_result(client, user):
    s = start(client, speak=True)
    i = go_to(client, s, "parrot")
    r = answer(client, s["id"], i, {"_assess": {"score": 100, "checked": [], "issues": []}})
    assert r.status_code == 422


def test_parrot_with_browser_transcript(client, user):
    s = start(client, speak=True)
    i = go_to(client, s, "parrot")
    es = LearnSession.objects.get(id=s["id"]).tasks[i]["item"]["es"]
    r = answer(client, s["id"], i, {"transcript": es.upper().rstrip(".?!")}).json()
    assert r["ok"] is True and r["done"] is True


# ---------- Minimalpaar und Wort sagen ----------

def test_pair_checks_which_word_was_heard(client, user, service):
    s = start(client, speak=True)
    i = go_to(client, s, "pair")
    it = LearnSession.objects.get(id=s["id"]).tasks[i]["item"]
    wrong = "b" if it["target"] == "a" else "a"
    service["/api/pair"] = {"pick": wrong, "conf": 0.9}
    r = record(client, s["id"], i).json()
    assert r["ok"] is False and r["done"] is False and r["feedback"]["heard"] == it[wrong]["es"]
    service["/api/pair"] = {"pick": it["target"], "conf": 0.9}
    r = record(client, s["id"], i).json()
    assert r["ok"] is True and r["done"] is True
    st = SoundStat.objects.get(user=user, sound=it["s"])
    assert (st.n, st.ok) == (2, 1)


def test_service_down_gives_503(client, user, monkeypatch):
    import urllib.error

    def down(*_):
        raise urllib.error.URLError("weg")
    monkeypatch.setattr(proxy, "_send", down)
    s = start(client, speak=True)
    i = go_to(client, s, "parrot")
    assert record(client, s["id"], i).status_code == 503
    assert LearnSession.objects.get(id=s["id"]).pos == i   # nichts verbraucht


def test_speech_only_for_speaking_tasks(client, user, service):
    s = start(client, speak=True)
    assert record(client, s["id"], s["pos"]).status_code in (409, 422)


def test_dictation_graded_like_typing(client, user):
    s = start(client, speak=False)
    i = go_to(client, s, "dict")
    es = LearnSession.objects.get(id=s["id"]).tasks[i]["item"]["es"]
    r = answer(client, s["id"], i, {"text": es.lower()}).json()
    assert r["ok"] is True and r["done"] is True


# ---------- Laut-Baustellen ----------

def test_sound_sites_in_overview(client, user):
    SoundStat.objects.create(user=user, sound="rr", n=5, ok=2)
    SoundStat.objects.create(user=user, sound="vok", n=5, ok=5)
    SoundStat.objects.create(user=user, sound="j", n=2, ok=0)    # zu wenig Versuche
    sites = client.get("/api/progress/overview").json()["sound_sites"]
    assert [x["id"] for x in sites] == ["rr"] and sites[0]["tip"] and sites[0]["rate"] == 40


def test_word_tasks_do_not_reveal_the_answer(client, user):
    """Regression (Review Aufgabe 5): „Wort sagen“ schickte a/accent/id mit, „Wort eintippen“ die ID."""
    from apps.learning.services import vocab
    from apps.learning.services.tasks import public
    for typ in ("vsay", "vtype"):
        it = public({"ch": "warm", "type": typ, "item": vocab.task_item("por_favor")})["item"]
        assert not {"a", "accent", "es", "id"} & set(it), (typ, it)
        assert it["de"]
