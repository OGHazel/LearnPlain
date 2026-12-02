"""Durchstich-Tests gegen echtes PostgreSQL mit dem echten content-Ordner."""
import json
from datetime import timedelta

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client
from django.utils import timezone

from apps.content.models import GameSlot, Word
from apps.learning.models import ReviewState
from apps.learning.srs import schedule


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        call_command("createcachetable", verbosity=0)
        call_command("import_content", dir=str(settings.BASE_DIR.parent / "content"), verbosity=0)


@pytest.fixture
def client(db):
    get_user_model().objects.create_user("max", password="geheim")
    c = Client(enforce_csrf_checks=True)
    c.get("/api/auth/csrf")
    r = c.post("/api/auth/login", json.dumps({"username": "max", "password": "geheim"}), content_type="application/json")
    assert r.status_code == 200
    c.defaults["HTTP_X_CSRFTOKEN"] = c.cookies["csrftoken"].value
    return c


def post(c, url, data=None):
    return c.post(url, json.dumps(data or {}), content_type="application/json")


def test_login_required(db):
    assert Client().get("/api/content/clusters").status_code == 401


def test_wrong_password(db):
    get_user_model().objects.create_user("max", password="geheim")
    r = Client().post("/api/auth/login", json.dumps({"username": "max", "password": "x"}), content_type="application/json")
    assert r.status_code == 401


def test_import_complete(db):
    assert Word.objects.count() > 5000
    assert GameSlot.objects.filter(game_id="satzpuzzle").count() >= 10


def test_clusters(client):
    data = client.get("/api/content/clusters").json()
    assert len(data) == 18 and data[0]["id"] == "A1-K1"
    assert any(s["game"] == "artikel_swipe" and s["ready"] for s in data[0]["slots"])


@pytest.mark.parametrize("game,cluster", [("artikel_swipe", "A1-K1"), ("ff_falle", "A1-K3"),
                                          ("satzpuzzle", "A1-K3"), ("satzpuzzle", "C1-K17")])
def test_round_and_finish(client, game, cluster):
    slot = GameSlot.objects.filter(game_id=game, cluster_id=cluster).first()
    tier = slot.tiers[0]
    r = post(client, f"/api/games/slots/{slot.id}/round?tier={tier}").json()
    assert r["implemented"] and len(r["items"]) >= 5, r
    it = r["items"][0]
    if game == "artikel_swipe":
        assert it["article"] in ("el", "la") and not it["word"].startswith(("el ", "la "))
    if game == "satzpuzzle":
        assert set(it["solution"]) <= set(it["tiles"])
    attempts = [{"item_id": x["id"], "correct": i % 2 == 0} for i, x in enumerate(r["items"])]
    res = post(client, f"/api/games/sessions/{r['session_id']}/finish", {"attempts": attempts}).json()
    assert res["total"] == len(attempts) and res["correct"] == (len(attempts) + 1) // 2
    assert ReviewState.objects.count() == len(attempts)
    summ = client.get("/api/progress/summary").json()
    if game != "satzpuzzle":
        assert next(c for c in summ["clusters"] if c["id"] == cluster)["seen"] >= 1


def test_puzzle_traps_not_in_solution(client):
    slot = GameSlot.objects.get(game_id="satzpuzzle", cluster_id="B2-K13")
    r = post(client, f"/api/games/slots/{slot.id}/round?tier=1").json()
    for it in r["items"]:
        extra = [t for t in it["tiles"] if t not in it["solution"]]
        assert all(t.lower() not in [s.lower() for s in it["solution"]] for t in extra)


def test_srs_schedule():
    class S:  # Minimaler Zustand ohne Datenbank
        reps = lapses = 0; interval = 0.0; ease = 2.5; due = None; last_grade = None
    s, now = S(), timezone.now()
    schedule(s, 2, now); assert s.interval == 1
    schedule(s, 2, now); assert s.interval == 3
    schedule(s, 2, now); assert s.interval == 7.5
    schedule(s, 0, now); assert s.interval == 0 and s.lapses == 1 and s.due - now == timedelta(minutes=10)


def test_review_endpoint(client):
    w = Word.objects.first()
    r = post(client, "/api/learning/review", {"item_id": w.id, "grade": 3}).json()
    assert r["interval"] == 3
    assert ReviewState.objects.get(item_id=w.id).reps == 1


def test_render_audio_dummy(client, tmp_path, settings):
    settings.AUDIO_DIR = tmp_path
    call_command("render_audio", engine="dummy", only="word", limit=5, verbosity=0)
    files = list(tmp_path.glob("*/*"))
    assert len(files) == 5
    from apps.content.models import AudioClip
    assert AudioClip.objects.count() == 5
    call_command("render_audio", engine="dummy", only="word", limit=5, verbosity=0)   # zweiter Lauf: nur Neues
    assert len(list(tmp_path.glob("*/*"))) == 10
    slot = GameSlot.objects.filter(game_id="artikel_swipe").first()
    clip = AudioClip.objects.first()
    from apps.content import services
    assert services.audio_url("word", clip.item_id).startswith("/audio/")
