"""Nachschub: Ein Fehler in der Wiederholung (Stoff einer abgehakten Lektion) lädt 5 Prüfaufgaben zur
selben Lektion nach, gleicher Fehlercode zuerst. Sind davon mindestens 3 falsch, bietet die App an, die
Lektion zu wiederholen. „Ja“ macht sie zur nächsten Tageslektion, auch wenn sie abgehakt war."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import LearnerProfile, LearnSession, LessonState, ReviewState
from apps.learning.services import clock, sessions

from .conftest import post
from .test_entry_check import wrong
from .test_session import answer, solve

DAY = date(2026, 3, 2)


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


@pytest.fixture
def learned_l01(client):
    """L01 ist gelernt, eine Regelkarte daraus ist heute fällig."""
    user = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=user, placed_on=DAY)
    LessonState.objects.create(user=user, lesson_id="L01", status=LessonState.LEARNED, day=DAY)
    ReviewState.objects.create(user=user, item_kind="rule", item_id="L01:0", skill="rule", due=clock.start_of(DAY))
    return user


def first_review(client):
    s = post(client, "/api/learning/sessions").json()
    assert s["tasks"][0]["type"] == "review"
    return s


def followups(sid):
    return [(k, t) for k, t in enumerate(LearnSession.objects.get(id=sid).tasks) if t.get("followup")]


def test_wrong_review_loads_five_tasks_of_that_lesson(client, learned_l01):
    s = first_review(client)
    r = answer(client, s["id"], 0, {"text": "falsch"}).json()
    assert r["ok"] is False
    fu = followups(s["id"])
    assert len(fu) == sessions.FOLLOWUP_TASKS and r["inserted"] >= sessions.FOLLOWUP_TASKS
    assert [k for k, _ in fu] == list(range(1, 1 + sessions.FOLLOWUP_TASKS))  # direkt im Anschluss
    l01 = catalog.lesson("L01")
    pool = l01.get("choice", []) + l01.get("mixed", []) + l01.get("type", [])
    of_lesson = {x["s"] for x in pool}  # Antworten sind gemischt (Aufgabe 17), darum am Satz erkennen
    assert all(t["followup"] == "L01" and t.get("test") and t["item"]["s"] in of_lesson for _, t in fu)
    code = catalog.lesson("L01")["srs"][0].get("code")
    if code and any(x.get("code") == code for x in pool):
        assert fu[0][1]["item"]["code"] == code  # gleicher Fehlercode zuerst
    # der Client sieht keine Lösungen, aber einen Hinweis, worum es geht
    pub = client.get(f"/api/learning/sessions/{s['id']}").json()["tasks"][1]
    assert "a" not in pub["item"] and pub.get("info")


def test_three_wrong_offers_to_repeat_the_lesson(client, learned_l01):
    s = first_review(client)
    answer(client, s["id"], 0, {"text": "falsch"})
    fu = [k for k, _ in followups(s["id"])]
    r = None
    for n, k in enumerate(fu):
        r = (wrong if n < 3 else solve)(client, s["id"], k).json()
    assert r["offer"] == {
        "lesson": "L01",
        "title": catalog.lesson("L01")["title"],
        "wrong": 3,
        "total": sessions.FOLLOWUP_TASKS,
    }


def test_two_wrong_offers_nothing(client, learned_l01):
    s = first_review(client)
    answer(client, s["id"], 0, {"text": "falsch"})
    fu = [k for k, _ in followups(s["id"])]
    results = [(wrong if n < 2 else solve)(client, s["id"], k).json() for n, k in enumerate(fu)]
    assert all(x.get("offer") is None for x in results)


def test_followups_do_not_trigger_more_followups(client, learned_l01):
    s = first_review(client)
    answer(client, s["id"], 0, {"text": "falsch"})
    for k, _ in followups(s["id"]):
        wrong(client, s["id"], k)
    assert len(followups(s["id"])) == sessions.FOLLOWUP_TASKS


def test_new_material_of_todays_lesson_loads_nothing(client, learned_l01):
    """Fehler beim neuen Stoff sind normal; Nachschub gibt es nur für Wiederholung."""
    LessonState.objects.filter(user=learned_l01).delete()
    ReviewState.objects.all().delete()
    s = post(client, "/api/learning/sessions").json()
    tasks = LearnSession.objects.get(id=s["id"]).tasks
    i = next(k for k, t in enumerate(tasks) if t["type"] == "choice")
    for k in range(i):
        solve(client, s["id"], k)
    answer(client, s["id"], i, {"o": (tasks[i]["item"]["a"] + 1) % len(tasks[i]["item"]["o"])})
    assert followups(s["id"]) == []


def test_yes_makes_the_lesson_next_daily_lesson(client, learned_l01):
    LessonState.objects.create(user=learned_l01, lesson_id="L02", status=LessonState.SKIPPED, day=DAY)
    nxt = next(L["id"] for L in catalog.lessons() if L["id"] not in ("L01", "L02"))  # Kursreihenfolge, nicht Nummer
    assert client.get("/api/learning/today").json()["plan"]["lesson"]["id"] == nxt
    r = post(client, "/api/learning/lessons/L01/repeat")
    assert r.status_code == 200, r.content
    assert not LessonState.objects.filter(user=learned_l01, lesson_id="L01").exists()
    plan = client.get("/api/learning/today").json()["plan"]
    assert plan["kind"] == "lesson" and plan["lesson"]["id"] == "L01"


def test_repeat_only_for_done_lessons(client, learned_l01):
    assert post(client, "/api/learning/lessons/L05/repeat").status_code == 409
    assert post(client, "/api/learning/lessons/L99/repeat").status_code == 404


def test_repeat_needs_login(db):
    from django.test import Client

    assert Client().post("/api/learning/lessons/L01/repeat").status_code in (401, 403)
