"""Einstiegs-Check: Lektionen, zu denen in der Einstufung keine Frage kam, werden geprüft, wenn sie
dran sind. 4 von 5 richtig = erkannt und übersprungen, sonst wird die Lektion normal gelernt."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import DayLog, LearnerProfile, LearnSession, LessonState, ReviewState
from apps.learning.services import clock, sessions

from .conftest import post
from .test_session import answer, server_task, solve

DAY = date(2026, 3, 2)


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


def third():
    """Dritte Lektion im Kurs (bis Aufgabe 10 L03; seitdem steht L38 „Zahlen, Uhrzeit, Datum“ an dieser Stelle)."""
    return catalog.lessons()[2]["id"]


@pytest.fixture
def placed_two(client, monkeypatch):
    """Schnelldurchlauf nur über L01 und L02, alles richtig: die dritte Lektion wurde nie gefragt.
    (Aufgabe 9: früher über QUICK_COUNT=2; seit die Fragen gestreut werden, träfe das L01 und L07.)"""
    alle = catalog.placement()
    monkeypatch.setattr(catalog, "placement", lambda: [it for it in alle if it["lesson"] in ("L01", "L02")])
    qs = client.get("/api/learning/placement").json()
    sol = {it["id"]: it for it in alle}
    r = post(client, "/api/learning/placement", {"answers": {q["id"]: sol[q["id"]]["a"] for q in qs}})
    assert r.json() == {"recognized": ["L01", "L02"], "start": third()}
    return get_user_model().objects.get(username="max")


def plan(client):
    return client.get("/api/learning/today").json()["plan"]


def wrong(client, sid, i):
    """Prüfaufgabe falsch beantworten (eine Antwort, dann erledigt)."""
    t = server_task(sid, i)
    it = t["item"]
    if t["type"] == "choice":
        return answer(client, sid, i, {"o": (it["a"] + 1) % len(it["o"])})
    return answer(client, sid, i, {"text": "xxx"})


def run_entry(client, n_wrong):
    s = post(client, "/api/learning/sessions").json()
    assert s["kind"] == "entry" and len(s["tasks"]) == sessions.ENTRY_TASKS
    r = None
    for i in range(len(s["tasks"])):
        r = (wrong if i < n_wrong else solve)(client, s["id"], i).json()
    assert r["finished"] is True
    return r["result"]


def test_untested_lesson_starts_with_entry_check(client, placed_two):
    p = plan(client)
    assert p["kind"] == "entry" and p["lesson"]["id"] == third() and p["chapters"] == ["check"]
    s = post(client, "/api/learning/sessions").json()
    assert {t["ch"] for t in s["tasks"]} == {"check"}
    # Prüfung ohne Hilfen; Aufgaben stammen aus der Lektion
    assert all(server_task(s["id"], i).get("test") for i in range(len(s["tasks"])))


def test_four_of_five_recognizes_lesson_and_moves_on(client, placed_two):
    res = run_entry(client, n_wrong=1)
    assert res["entry"] == {"lesson": third(), "passed": True, "right": 4, "total": 5}
    assert LessonState.objects.get(user=placed_two, lesson_id=third()).status == "skipped"
    assert ReviewState.objects.filter(user=placed_two, item_kind="rule", item_id__startswith=f"{third()}:").exists()
    # am selben Tag geht es weiter: nächste ungeprüfte Lektion bekommt ihren Check
    p = plan(client)
    assert p["kind"] == "entry" and p["lesson"]["id"] == catalog.lessons()[3]["id"]  # vierte im Kurs
    assert post(client, "/api/learning/sessions").status_code == 200


def test_three_of_five_means_learning_the_lesson(client, placed_two):
    res = run_entry(client, n_wrong=2)
    assert res["entry"]["passed"] is False and res["entry"]["right"] == 3
    assert not LessonState.objects.filter(user=placed_two, lesson_id=third()).exists()
    p = plan(client)
    assert p["kind"] == "lesson" and p["lesson"]["id"] == third()
    s = post(client, "/api/learning/sessions").json()  # gleicher Tag: Lektion startet trotzdem
    assert s["kind"] == "lesson" and s["lesson"]["id"] == third()


def test_entry_check_is_not_a_learning_day(client, placed_two):
    run_entry(client, n_wrong=0)
    assert not DayLog.objects.filter(user=placed_two).exists()


def test_lessons_asked_in_placement_get_no_entry_check(client):
    qs = client.get("/api/learning/placement").json()
    sol = {it["id"]: it for it in catalog.placement()}
    post(client, "/api/learning/placement", {"answers": {q["id"]: (1 - sol[q["id"]]["a"]) for q in qs}})
    p = plan(client)
    assert p["kind"] == "lesson" and p["lesson"]["id"] == "L01"


def test_existing_learners_keep_their_way(client):
    """Schon eingestufte Lernende ohne Prüfliste: keine Einstiegs-Checks für ihre nächste Lektion."""
    user = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=user, placed_on=DAY, tested=None)
    assert plan(client)["kind"] == "lesson"


def test_reload_resumes_the_entry_check(client, placed_two):
    """Regression (Review Aufgabe 5): Neuladen baute jedes Mal einen neuen Check, alte blieben offen."""
    a = post(client, "/api/learning/sessions").json()
    solve(client, a["id"], 0)
    b = post(client, "/api/learning/sessions").json()
    assert b["id"] == a["id"] and b["pos"] == 1
    assert LearnSession.objects.filter(user=placed_two, finished_at__isnull=True).count() == 1
