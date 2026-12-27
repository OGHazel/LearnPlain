"""Aufgabe 14: Wortkarte mit allen Formen, angetippte und selbst geschriebene Wörter im Vokabelheft."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import LearnerProfile, LessonState, ReviewState
from apps.learning.services import clock, scenarios, seen, tasks

from .conftest import post
from .test_session import answer, server_task, solve

DAY = date(2026, 3, 2)
TAPS = "/api/learning/taps"


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


@pytest.fixture
def user(client):
    u = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=u, placed_on=DAY)
    return u


def card(client, wid):
    r = client.get(f"/api/learning/vocab/{wid}")
    assert r.status_code == 200, r.content
    return r.json()


def rows(c, title):
    return dict(next(s["rows"] for s in c["sections"] if s["title"] == title))


def test_verb_card_shows_every_tense(client, user):
    c = card(client, "tener")
    titles = [s["title"] for s in c["sections"]]
    assert titles == [
        "Präsens", "Perfecto", "Indefinido", "Imperfecto", "Pluscuamperfecto", "Futuro", "Condicional",
        "Subjuntivo Präsens", "Subjuntivo Imperfecto", "Imperativ", "Gerundio und Partizip",
    ]  # fmt: skip
    assert rows(c, "Indefinido")["yo"] == "tuve"
    assert rows(c, "Perfecto")["nosotros/-as"] == "hemos tenido"
    assert c["de"] and c["ex"][0] and c["recognize"] is None  # noch nicht im Heft, trotzdem abrufbar


def test_noun_adjective_and_phrase_cards(client, user):
    assert rows(card(client, "luz"), "Formen") == {"Einzahl": "la luz", "Mehrzahl": "las luces"}
    assert set(rows(card(client, "blanco"), "Formen").values()) == {"blanco", "blanca", "blancos", "blancas"}
    c = card(client, "de_donde_eres")
    assert [s["title"] for s in c["sections"]] == ["Präsens"] and rows(c, "Präsens")["yo"] == "de dónde soy"
    assert rows(card(client, "me_gusta"), "Formen")["a ti"] == "te gusta / te gustan"
    assert card(client, "hola")["sections"] == []


def test_card_of_unknown_word(client, user):
    assert client.get("/api/learning/vocab/gibtsnicht").status_code == 404


def test_tapped_word_becomes_a_weak_word(client, user):
    r = post(client, TAPS, {"form": "Tuvieron"})
    assert r.json() == {"word": {"id": "tener", "es": "tener"}, "new": True}
    entry = next(w for w in client.get("/api/learning/vocab").json() if w["id"] == "tener")
    assert entry["recognize"]["interval"] == 0 and entry["produce"]["interval"] == 0
    assert entry["recognize"]["due"] == (DAY + timedelta(days=1)).isoformat()
    assert post(client, TAPS, {"form": "tengo"}).json()["new"] is False  # dasselbe Wort nicht doppelt
    assert ReviewState.objects.filter(user=user, item_id="tener").count() == 2


def test_tapping_a_known_word_keeps_its_progress(client, user):
    st = ReviewState.objects.create(
        user=user, item_kind="word", item_id="casa", skill="recognize", interval=30, reps=6, due=clock.day_offset(20)
    )
    post(client, TAPS, {"form": "casas"})
    st.refresh_from_db()
    assert st.interval == 30 and st.reps == 6  # Tippen dient oft nur dem Anhören
    assert clock.local_date(st.due) == DAY + timedelta(days=1)


@pytest.mark.parametrize("form", ["la", "que", "xilofón"])
def test_function_words_and_unknown_words_are_not_saved(client, user, form):
    assert post(client, TAPS, {"form": form}).json() == {"word": None, "new": False}
    assert not ReviewState.objects.filter(user=user).exists()


def test_tap_input_is_checked(client, user):
    assert post(client, TAPS, {"form": ""}).status_code == 422
    assert post(client, TAPS, {"form": "x" * 41}).status_code == 422
    from django.test import Client

    assert Client().post(TAPS, "{}", content_type="application/json").status_code in (401, 403)


def test_words_of_a_written_sentence_enter_the_notebook(client, user):
    """„Längere Sätze, die ich übersetzen konnte“ zählten bisher nicht für das Heft."""
    order = next(x for L in catalog.lessons() for x in L.get("order", []) if len(x["w"]) >= 5)
    task = {"ch": "practice", "type": "order", "item": order, "st": {"tries": 0, "first": True, "phase": "text"}}
    text = " ".join(order["w"])
    res = tasks.handle(task, {"text": text}, catalog.is_word_form)
    assert tasks.written(task, {"text": text}, res) == text
    assert seen.practiced(user, text) == len(catalog.word_ids(text)) > 0
    st = ReviewState.objects.filter(user=user, item_id=catalog.word_ids(text)[0]).first()
    assert st.interval == seen.SEEN_DAYS and clock.local_date(st.due) == DAY + timedelta(days=seen.SEEN_DAYS)


def test_wrong_answers_add_nothing():
    task = {"type": "type", "item": {"a": ["vivo"]}}
    assert tasks.written(task, {"text": "vive"}, {"ok": False, "done": True, "feedback": {}}) == ""
    assert tasks.written(task, {"text": "vivoo"}, {"ok": True, "done": True, "feedback": {"near": True}}) == ""


def test_session_fills_the_notebook(client, user):
    """Eine ganze Lektion spielen: Auch Wörter aus getippten Antworten stehen danach im Heft."""
    s = post(client, "/api/learning/sessions", {"kind": "pick", "lesson": "L04"}).json()
    typed = [t["item"]["a"][0] for i in range(len(s["tasks"])) if (t := server_task(s["id"], i))["type"] == "type"]
    i = s["pos"]
    while not (r := solve(client, s["id"], i).json())["finished"]:
        i = r["next"]
    want = {w for a in typed for w in catalog.word_ids(a)}
    have = set(ReviewState.objects.filter(user=user, item_kind="word").values_list("item_id", flat=True))
    assert want and want <= have
    assert answer(client, s["id"], 0, {}).status_code == 409


# ---------- Szenarien zählen, was wirklich vorkommt ----------


def test_scenarios_count_their_real_words(client, user):
    totals = {s["id"]: s["words"]["total"] for s in client.get("/api/learning/scenarios").json()}
    assert len(set(totals.values())) > 20 and min(totals.values()) > 10  # bisher überall genau 10
    for sc in catalog.scenarios():
        key = scenarios.key_words(sc)
        assert 6 <= len(key) <= 14 and len(set(scenarios.words_of(sc))) == len(scenarios.words_of(sc))


def test_every_listed_word_occurs_in_the_scenario(db):
    """Vorher kam in der Mitte nur jedes zweite Wort der Liste im Szenario vor."""
    import json
    import re

    for sc in catalog.scenarios():
        text = json.dumps(sc["units"][1:], ensure_ascii=False).replace("\\n", " ").lower()
        toks = set(re.findall(r"[^\W_]+", text))
        for wid in scenarios.words_of(sc):
            forms = catalog.words()[wid]["extra"]["inflected"]
            assert any(set(re.findall(r"\w+", f)) <= toks for f in forms), (sc["id"], wid)


def test_words_of_recognized_lessons_count_as_known(client, user):
    sc = catalog.scenario("A1-K1-S2")
    before = scenarios.count(sc, scenarios.word_state(user, scenarios.words_of(sc)))
    L = max(catalog.lessons(), key=lambda L: len(set(L.get("words", [])) & set(scenarios.words_of(sc))))
    LessonState.objects.create(user=user, lesson_id=L["id"], status=LessonState.SKIPPED, day=DAY)
    after = scenarios.count(sc, scenarios.word_state(user, scenarios.words_of(sc)))
    assert after["ok"] > before["ok"] == 0 and after["total"] == before["total"]


@pytest.mark.parametrize(
    "text, want",
    [
        ("Me llamo Tomás.", ["llamar"]),
        ("Soy Lola y vivo en Dolores İİİİİİ", ["ser", "vivir"]),
        ("ME GUSTA LA MESA", ["gustar", "mesa"]),
        ("La mesa es grande. Mesas, ¿Mesa? «Mesa»", ["mesa", "ser", "grande"]),
    ],
)
def test_names_are_not_vocabulary(user, text, want):
    """Regression (Review): Tomás stand als tomar, Lola als lo, Dolores als dolor im Heft."""
    assert catalog.word_ids(text) == want


def test_stripped_pronouns_leave_no_function_words(user):
    assert catalog.word_id("lola") is None
