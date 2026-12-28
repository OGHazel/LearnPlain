"""Frei lernen (Aufgabe 19): alle Wörter stöbern, auswählen, merken oder gleich lernen."""

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import LearnerProfile, LearnSession, ReviewState
from apps.learning.services import clock

from .conftest import post
from .test_garden import plant
from .test_session import answer, server_task, solve


@pytest.fixture
def user(client):
    u = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=u, placed_on=clock.today())
    return u


def discover(client, **params):
    return client.get("/api/learning/discover", params).json()


def test_browse_all_words_in_pages(client, user):
    first = discover(client)
    assert first["total"] == len(catalog.words()) and len(first["items"]) == first["page"] == 50
    second = discover(client, offset=50)
    assert not {w["id"] for w in first["items"]} & {w["id"] for w in second["items"]}
    assert first["items"][0]["cluster"] == "A1-K1"  # Reihenfolge des Kurses
    assert discover(client, offset=99999)["items"] == []


def test_filters_combine(client, user):
    r = discover(client, level="A2", wt="V")
    assert r["total"] > 50 and all(w["cluster"].startswith("A2") and w["wt"] == "V" for w in r["items"])
    one = discover(client, cluster="A1-K2")
    assert {w["cluster"] for w in one["items"]} == {"A1-K2"}
    assert discover(client, cluster="gibtsnicht")["total"] == 0


def test_search_finds_forms_and_german(client, user):
    assert "tener" in [w["id"] for w in discover(client, q="tengo")["items"]]
    assert "mesa" in [w["id"] for w in discover(client, q="Tisch")["items"]]


def test_only_new_hides_the_notebook(client, user):
    ids = plant(user, 3)
    assert discover(client, new=1)["total"] == discover(client)["total"] - 3
    shown = discover(client, q=catalog.words()[ids[0]]["es"])["items"]
    mine = next(w for w in shown if w["id"] == ids[0])
    assert mine["recognize"]["interval"] == 0  # im Heft: mit Stufe


@pytest.mark.parametrize("params", [{"offset": -1}, {"q": "x" * 61}, {"level": "x" * 9}, {"offset": "abc"}])
def test_bad_filters_are_422(client, user, params):
    assert client.get("/api/learning/discover", params).status_code == 422


def test_remember_words_for_tomorrow(client, user):
    ids = ["mesa", "libro", "tener", "gato", "casa"]
    r = post(client, "/api/learning/vocab", {"words": ids}).json()
    assert r == {"added": 5, "known": 0}
    due = ReviewState.objects.filter(user=user, skill="recognize").values_list("due", flat=True)
    assert {clock.local_date(d) for d in due} == {clock.local_date(clock.day_offset(1))} and len(due) == 5
    ReviewState.objects.filter(item_id="mesa").update(interval=30)
    assert post(client, "/api/learning/vocab", {"words": ["mesa", "mesa"]}).json() == {"added": 0, "known": 1}
    assert ReviewState.objects.filter(item_id="mesa", interval=30).count() == 2  # Lernstand bleibt


@pytest.mark.parametrize("words", [[], ["mesa"] * 21, ["gibtsnicht"], ["x" * 81], [5]])
def test_bad_selection_is_422_and_changes_nothing(client, user, words):
    assert post(client, "/api/learning/vocab", {"words": words}).status_code == 422
    if words:
        body = {"kind": "learn", "words": words}
        assert post(client, "/api/learning/sessions", body).status_code == 422
    assert not ReviewState.objects.exists() and not LearnSession.objects.exists()


def test_learn_selected_words_right_away(client, user):
    ids = ["mesa", "libro", "tener", "gato", "casa", "coche", "agua"]
    s = post(client, "/api/learning/sessions", {"kind": "learn", "words": ids}).json()
    kinds = [t["type"] for t in s["tasks"]]
    assert s["kind"] == "learn" and kinds.count("vintro") == 2  # höchstens fünf neue auf einmal
    assert kinds.count("vmc") == kinds.count("vtype") == 7
    assert ReviewState.objects.filter(user=user).count() == 14  # gleich gemerkt, auch wenn man abbricht
    again = post(client, "/api/learning/sessions", {"kind": "learn"}).json()
    assert again["id"] == s["id"]  # ohne Auswahl: angefangene Runde
    i = 0
    while not (r := solve(client, s["id"], i).json())["finished"]:
        i = r["next"]
    assert r["result"]["pct"] == 100
    assert ReviewState.objects.filter(user=user, skill="produce", reps=1).count() == 7
    assert client.get("/api/learning/today").json()["done"] is False  # zusätzlich zur Tagessitzung
    assert post(client, "/api/learning/sessions", {"kind": "learn"}).status_code == 409


def test_a_new_selection_starts_a_new_round(client, user):
    a = post(client, "/api/learning/sessions", {"kind": "learn", "words": ["mesa"]}).json()
    b = post(client, "/api/learning/sessions", {"kind": "learn", "words": ["libro", "gato"]}).json()
    assert a["id"] != b["id"]
    assert {server_task(b["id"], k)["item"].get("id") for k in (1, 2)} == {"libro", "gato"}
    assert answer(client, a["id"], 0, {}).status_code == 200  # die alte lässt sich noch beenden


def test_choosing_an_older_selection_again_wins(client, user):
    """Auswahl A anfangen, dann B, dann wieder A: Die Lernseite (ohne Wörter) muss A zeigen, nicht B."""
    a = post(client, "/api/learning/sessions", {"kind": "learn", "words": ["casa"]}).json()
    b = post(client, "/api/learning/sessions", {"kind": "learn", "words": ["perro"]}).json()
    again = post(client, "/api/learning/sessions", {"kind": "learn", "words": ["casa"]}).json()
    assert len({a["id"], b["id"], again["id"]}) == 3
    assert post(client, "/api/learning/sessions", {"kind": "learn"}).json()["id"] == again["id"]
