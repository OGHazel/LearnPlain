"""Formen-Trainer (Aufgabe 19): Konjugationen je Zeit, streng bewertet, Wachstum je Verb und Zeit."""

import pytest
from django.contrib.auth import get_user_model

from apps.learning.models import ErrorLog, LearnerProfile, LearnSession, ReviewState
from apps.learning.services import clock, garden, reviews, verb_forms

from .conftest import post
from .test_session import answer, server_task


@pytest.fixture
def user(client):
    u = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=u, placed_on=clock.today())
    return u


def own(user, *ids):
    for i in ids:
        reviews.add_new(user, "word", i, reviews.RECOGNIZE, clock.day_offset(5))


def start(client, code="indef", scope="all"):
    return post(client, "/api/learning/sessions", {"kind": "forms", "code": code, "scope": scope})


CHECK = [
    # Verb, Zeit, Person, Eingabe, richtig?, Hinweis Akzent?, Fehlercode
    ("tener", "indef", 0, "tuve", True, False, None),
    ("tener", "indef", 0, " Tuve. ", True, False, None),
    ("tener", "indef", 0, "yo tuve", True, False, None),
    ("tener", "indef", 0, "él tuve", False, False, "PER"),
    ("tener", "indef", 0, "tuvé", False, False, "ORT"),  # Akzent zu viel ist gelernt falsch
    ("tener", "indef", 0, "tení", False, False, "PER"),
    ("tener", "indef", 0, "tuvo", False, False, "PER"),
    ("tener", "indef", 0, "tengo", False, False, "TEM"),
    ("tener", "indef", 0, "tenga", False, False, "MOD"),
    ("hablar", "indef", 2, "hablo", False, False, "TEM"),  # hablo ist Präsens, kein vergessener Akzent
    ("hablar", "fut", 0, "hablare", True, True, None),  # vergessener Akzent, keine andere Form
    ("hablar", "pres", 3, "nosotras hablamos", True, False, None),
    ("tener", "subjimp", 0, "tuviese", True, False, None),
    ("quedarse", "pres", 0, "me quedo", True, False, None),
    ("quedarse", "pres", 0, "quedo", False, False, "PER"),
]


@pytest.mark.parametrize("wid, tense, person, typed, ok, accent, code", CHECK)
def test_forms_are_checked_strictly(client, wid, tense, person, typed, ok, accent, code):
    r = verb_forms.check(wid, tense, person, typed)
    assert (r["ok"], r["accent"], r["code"]) == (ok, accent, code)


def test_wrong_form_is_explained(client):
    assert "él, ella, usted" in verb_forms.check("tener", "indef", 0, "tuvo")["hint"]
    assert "Präsens" in verb_forms.check("tener", "indef", 0, "tengo")["hint"]


def test_overview_of_tenses(client, user):
    own(user, "tener", "hablar", "mesa")
    o = client.get("/api/learning/forms").json()
    keys = [t["key"] for t in o["tenses"]]
    assert keys[:3] == ["pres", "perf", "indef"] and "dat" not in keys
    assert o["own"] == 2 and o["verbs"] > 900 and o["due"] == 0
    assert o["tenses"][0]["stages"] == [0, 0, 0, 0]


def test_round_with_own_verbs(client, user):
    own(user, "tener", "hablar")
    s = start(client, scope="mine").json()
    assert s["kind"] == "forms" and len(s["tasks"]) == 12
    seen = set()
    for i, t in enumerate(s["tasks"]):
        assert t["type"] == "form" and "a" not in t["item"] and "help" not in t["item"]
        assert t["item"]["es"] in ("tener", "hablar") and t["item"]["tense"] == "Indefinido"
        full = server_task(s["id"], i)["item"]
        assert full["a"][0] not in str(t)  # die Lösung steht nirgends
        seen.add((full["id"], full["person"]))
    assert len(seen) == 12  # keine Form doppelt
    assert start(client, scope="mine").json()["id"] == s["id"]  # fortsetzen


def test_no_own_verbs_is_a_clear_hint(client, user):
    r = start(client, scope="mine")
    assert r.status_code == 409 and "Verben" in r.json()["detail"]


@pytest.mark.parametrize("body", [{"code": "gibts"}, {"code": "dat"}, {"code": "pres", "scope": "x"}])
def test_bad_tense_or_scope_is_422(client, user, body):
    assert post(client, "/api/learning/sessions", {"kind": "forms", **body}).status_code == 422


def test_verb_and_tense_grow_together(client, user):
    own(user, "tener", "hablar")
    s = start(client, scope="mine").json()
    for i in range(12):
        t = server_task(s["id"], i)["item"]
        r = answer(client, s["id"], i, {"text": t["a"][0]}).json()
    assert r["finished"] is True and r["result"]["left"] == 0
    cards = ReviewState.objects.filter(user=user, item_kind="form")
    assert sorted(cards.values_list("item_id", "interval")) == [("hablar:indef", 1), ("tener:indef", 1)]
    assert client.get("/api/learning/forms").json()["tenses"][2]["stages"] == [2, 0, 0, 0]


def test_a_mistake_comes_again_and_counts(client, user):
    own(user, "tener")
    s = start(client, scope="mine").json()
    r = answer(client, s["id"], 0, {"text": "zzz"}).json()
    right = server_task(s["id"], 0)["item"]["a"][0]
    assert r["done"] is True and r["ok"] is False and r["feedback"]["exact"] == right and r["inserted"] == 1
    assert ReviewState.objects.get(item_kind="form").interval == 0
    assert ErrorLog.objects.filter(user=user, code="PER").count() == 1


def test_weak_and_due_forms_come_first(client, user):
    for wid, iv, due in (("tener", 1, -2), ("hablar", 30, -1), ("comer", 5, 3)):
        ReviewState.objects.create(
            user=user, item_kind="form", item_id=f"{wid}:indef", skill="produce", interval=iv, due=clock.day_offset(due)
        )
    assert client.get("/api/learning/forms").json()["due"] == 2
    s = start(client, code="").json()  # alles Fällige, über alle Zeiten
    assert {t["item"]["es"] for t in s["tasks"]} == {"tener", "hablar"}


def test_nothing_due(client, user):
    assert start(client, code="").status_code == 409


def test_impersonal_verbs_only_ask_existing_forms(client, user):
    own(user, "llover")
    s = start(client, code="pres", scope="mine").json()
    assert [t["item"]["who"] for t in s["tasks"]] == ["él, ella, usted"]


def test_forms_do_not_touch_the_daily_session(client, user):
    for k in range(40):
        ReviewState.objects.create(
            user=user, item_kind="form", item_id=f"v{k}:pres", skill="produce", due=clock.day_offset(0)
        )
    t = client.get("/api/learning/today").json()
    assert t["plan"]["due"] == 0 and t["plan"]["kind"] != "review" and garden.count_due(user) == 0
    assert t["free"]["forms"] == 0  # Verben, die es nicht (mehr) gibt, zählen nicht


def test_abandoned_round_leaves_no_trace(client, user):
    own(user, "tener")
    start(client, scope="mine")
    assert not ReviewState.objects.filter(item_kind="form").exists()
    assert LearnSession.objects.count() == 1
