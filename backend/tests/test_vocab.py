"""Vokabeln: Erkennen und Sagen getrennt, Synonyme, Suche nach Formen, Vokabelheft."""

import json
import subprocess
import sys
from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.content.services import catalog
from apps.learning.models import ErrorLog, LearnerProfile, ReviewState
from apps.learning.services import clock, tasks, vocab

from .conftest import post
from .test_lessons_content import CONTENT, TOOLS
from .test_session import answer, server_task, solve, start

MONDAY = date(2026, 3, 2)


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: MONDAY)


@pytest.fixture
def placed(client):
    user = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=user, placed_on=MONDAY)
    return user


def due_word(user, wid, skill, reps=0):
    return ReviewState.objects.create(
        user=user, item_kind="word", item_id=wid, skill=skill, reps=reps, interval=3, due=clock.start_of(MONDAY)
    )


def find(s, typ):
    return next(k for k, t in enumerate(s["tasks"]) if t["type"] == typ)


def test_flip_changes_only_recognize(client, placed):
    rec = due_word(placed, "mesa", "recognize")
    ReviewState.objects.create(
        user=placed, item_kind="word", item_id="mesa", skill="produce", due=clock.start_of(MONDAY + timedelta(days=9))
    )
    s = start(client)
    i = find(s, "vflip")
    assert s["tasks"][i]["item"]["es"] == "la mesa" and s["pos"] == 0
    for k in range(i):
        solve(client, s["id"], k)
    r = answer(client, s["id"], i, {"knew": True}).json()
    assert r["ok"] is True
    rec.refresh_from_db()
    assert rec.reps == 1
    assert ReviewState.objects.get(user=placed, item_id="mesa", skill="produce").reps == 0


def test_type_word_wrong_article_is_gen(client, placed):
    prod = due_word(placed, "mesa", "produce")
    s = start(client)
    i = find(s, "vtype")
    assert s["tasks"][i]["item"]["de"] and "es" not in s["tasks"][i]["item"]  # Lösung bleibt auf dem Server
    for k in range(i):
        solve(client, s["id"], k)
    r = answer(client, s["id"], i, {"text": "el mesa"}).json()
    assert r["ok"] is False and r["feedback"]["exact"] == "la mesa"
    prod.refresh_from_db()
    assert prod.lapses == 1
    assert ErrorLog.objects.filter(user=placed, code="GEN").exists()


def test_synonym_task_for_well_known_word(client, placed):
    w = catalog.words()["zumo"]
    ReviewState.objects.create(
        user=placed,
        item_kind="word",
        item_id="zumo",
        skill="produce",
        reps=3,
        interval=8,
        due=clock.start_of(MONDAY + timedelta(days=5)),
    )
    due_word(placed, "mesa", "recognize")  # damit es ein Aufwärmen gibt
    s = start(client)
    i = find(s, "vsyn")
    assert s["tasks"][i]["item"]["es"] == w["es"]
    t = server_task(s["id"], i)
    assert t["item"]["a"] == ["el jugo"]


def test_game_answers_still_count_as_recognize(client, placed):
    post(client, "/api/learning/review", {"item_id": "mesa", "grade": 2})
    assert ReviewState.objects.get(user=placed, item_id="mesa").skill == "recognize"


# ---------- Suche nach Formen ----------


def test_build_forms_contains_conjugations():
    out = subprocess.run(
        [sys.executable, str(TOOLS / "build_forms.py"), "--stdout"],
        capture_output=True,
        text=True,
        env={"CONTENT_ROOT": str(CONTENT)},
        check=True,
    ).stdout
    forms = json.loads(out)
    assert "tengo" in forms["tener"]["flat"] and "mesas" in forms["mesa"]["flat"]


@pytest.mark.parametrize("q,wid", [("tengo", "tener"), ("mesas", "mesa"), ("Mesa", "mesa"), ("hablamos", "hablar")])
def test_search_by_form(client, q, wid):
    r = client.get(f"/api/content/words?q={q}")
    assert r.status_code == 200 and wid in [w["id"] for w in r.json()]


def test_search_too_short(client):
    assert client.get("/api/content/words?q=x").status_code == 422


# ---------- Vokabelheft ----------


def test_notebook_shows_own_words_with_memory(client, placed):
    due_word(placed, "mesa", "recognize")
    due_word(placed, "hablar", "produce")
    other = get_user_model().objects.create_user("eva", password="geheim-geheim")
    ReviewState.objects.create(user=other, item_kind="word", item_id="tener", skill="recognize")
    data = client.get("/api/learning/vocab").json()
    ids = {w["id"] for w in data}
    assert ids == {"mesa", "hablar"}
    mesa = next(w for w in data if w["id"] == "mesa")
    assert mesa["recognize"]["interval"] == 3 and mesa["produce"] is None and mesa["de"]
    verbs = client.get("/api/learning/vocab?wt=V").json()
    assert [w["id"] for w in verbs] == ["hablar"]
    assert client.get("/api/learning/vocab?q=hablamos").json()[0]["id"] == "hablar"


def test_notebook_needs_login(db):
    assert Client().get("/api/learning/vocab").status_code == 401


def test_games_only_get_words_due_for_recognition(client, placed):
    """Regression (Review PR #9): kein Wort doppelt, nur Erkennen zählt für Spiele."""
    from apps.learning.services import reviews

    for skill in ("recognize", "produce"):
        due_word(placed, "mesa", skill)
    due_word(placed, "hablar", "produce")
    assert reviews.due_ids(placed, "word") == ["mesa"]
    assert [w["id"] for w in client.get("/api/learning/due").json()] == ["mesa"]


# ---------- Aufgabe 17: gleiche Bedeutung, Zusätze in Klammern, Artikel ----------


def by_es(es):
    return next(w["id"] for w in catalog.words().values() if w["es"] == es)


def vtype(wid, text):
    task = {"ch": "practice", "type": "vtype", "item": vocab.task_item(wid)}
    return tasks.handle(task, {"text": text}, catalog.is_word_form)


def test_words_never_show_the_internal_hint(db):
    """„la cocina (cocina)“: Der Zusatz trennt nur gleich geschriebene Einträge, er gehört nicht auf den Schirm."""
    assert not [w["es"] for w in catalog.words().values() if "(" in w["es"]]


def test_word_with_the_same_meaning_counts(db):
    r = vtype(by_es("mucho gusto"), "encantado")
    assert r["ok"] is True and r["feedback"]["other"] is True and r["feedback"]["exact"] == "mucho gusto"
    assert r["srs"][0][3] == 1  # gesucht war das andere Wort: etwas früher wieder zeigen, nicht zurücksetzen
    assert vtype(by_es("contestar"), "responder")["ok"] is True
    assert vtype(by_es("contestar"), "comer")["ok"] is False


def test_same_meaning_never_reaches_the_client(db):
    t = {"ch": "practice", "type": "vtype", "item": vocab.task_item(by_es("contestar"))}
    assert "alt" not in tasks.public(t)["item"]


def test_article_is_only_required_when_the_german_has_one(db):
    assert vtype(by_es("el lunes"), "lunes")["ok"] is True
    assert vtype(by_es("la mesa"), "mesa")["ok"] is False


def test_no_second_right_option_in_vocab_choice(db):
    """Ablenker dürfen keine weitere Bedeutung des gefragten Wortes sein."""
    import random

    for w in list(catalog.words().values())[:1500]:
        it = vocab.mc_item(w["id"], [], random.Random(1))
        assert not [o for k, o in enumerate(it["o"]) if k != it["a"] and o in w["de"]], w["id"]


def test_tapped_word_shows_each_meaning_once(db):
    """Review Aufgabe 17: Ohne Klammerzusatz sahen zwei Einträge gleich aus und erschienen doppelt."""
    hits = catalog.lookup("fianza")
    assert hits == [{"es": "la fianza", "de": ["die Kaution"]}]
    for form in catalog._forms(catalog.version()):
        seen = [(h["es"], tuple(h["de"])) for h in catalog.lookup(form)]
        assert len(seen) == len(set(seen)), form
