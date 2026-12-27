"""Tempo des Neustoffs: spätestens alle 3 Tage eine neue Lektion, auch wenn viele Karten fällig sind.
Zusätzlich kann man eine offene Lektion selbst wählen (Zusatzsitzung, blockiert die Tagessitzung nicht)."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.learning.models import DayLog, LearnerProfile, LearnSession, LessonState, ReviewState
from apps.learning.services import clock, planner

from .conftest import post
from .test_session import solve

DAY = date(2026, 3, 10)


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "_base_today", lambda: DAY)


@pytest.fixture
def user(client):
    u = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=u, placed_on=DAY - timedelta(days=20))
    return u


def learned(user, lid, days_ago):
    LessonState.objects.create(user=user, lesson_id=lid, status=LessonState.LEARNED, day=DAY - timedelta(days=days_ago))


def many_due(user, n=60):
    """Viele fällige Regelkarten. Wörter bremsen neuen Stoff nicht mehr: Die Tagessitzung nimmt höchstens zwölf
    davon, der Rest wartet im Wörterbuch (test_garden.py)."""
    ReviewState.objects.bulk_create(
        [
            ReviewState(user=user, item_kind="rule", item_id=f"X:{k}", skill="rule", due=clock.start_of(DAY))
            for k in range(n)
        ]
    )


def plan(client):
    return client.get("/api/learning/today").json()["plan"]


# ---------- spätestens alle 3 Tage ----------


def test_many_due_and_last_lesson_two_days_ago_means_review(client, user):
    learned(user, "L01", 2)
    many_due(user)
    assert plan(client)["kind"] == "review"


def test_three_days_without_new_lesson_brings_one_despite_backlog(client, user):
    learned(user, "L01", 3)
    many_due(user)
    p = plan(client)
    assert p["kind"] == "lesson" and p["lesson"]["id"] == "L02"
    assert "warm" in p["chapters"]  # die fälligen Karten laufen trotzdem mit


def test_skipped_lessons_do_not_count_as_new(client, user):
    """Eingestufte Lektionen sind kein Neustoff: es zählt die letzte wirklich gelernte (sonst der Einstufungstag)."""
    LessonState.objects.create(user=user, lesson_id="L01", status=LessonState.SKIPPED, day=DAY)
    many_due(user)
    assert plan(client)["kind"] == "lesson"  # Einstufung vor 20 Tagen, seitdem nichts Neues


@pytest.mark.parametrize("seed", range(8))
def test_simulation_brings_new_lesson_at_least_every_three_learning_days(client, user, seed):
    """Fester Startwert, damit der Test nicht vom Zufall abhängt. Gezählt wird in Lerntagen: Am Pausentag
    lernt niemand, die fällige Lektion kommt dann am nächsten Lerntag."""
    from apps.learning.services import simulation

    learned(user, "L01", 1)
    rows = [r for r in simulation.simulate(user, 21, seed=seed)["days"] if not r["rest"]]
    lesson_idx = [k for k, r in enumerate(rows) if r.get("kind") == "lesson"]
    gaps = [b - a for a, b in zip([-1] + lesson_idx, lesson_idx, strict=False)]
    assert lesson_idx and max(gaps) <= planner.MAX_DAYS_WITHOUT_NEW


# ---------- Lektion selbst wählen ----------


def test_pick_open_lesson_as_extra_session(client, user):
    learned(user, "L01", 1)
    r = post(client, "/api/learning/sessions", {"kind": "pick", "lesson": "L04"})
    assert r.status_code == 200, r.content
    s = r.json()
    assert s["kind"] == "pick" and s["lesson"]["id"] == "L04"
    assert {t["ch"] for t in s["tasks"]} >= {"neu", "practice", "apply"}
    i = s["pos"]
    while not (res := solve(client, s["id"], i).json())["finished"]:
        i = res["next"]
    assert res["result"]["can"] and LessonState.objects.get(user=user, lesson_id="L04").status == "learned"
    assert DayLog.objects.filter(user=user, day=DAY).exists()
    # Tagessitzung bleibt möglich und nimmt die nächste offene Lektion in Kursreihenfolge
    daily = post(client, "/api/learning/sessions").json()
    assert daily["kind"] == "lesson" and daily["lesson"]["id"] == "L02"


def test_picked_lesson_counts_for_the_three_day_rule(client, user):
    learned(user, "L01", 5)
    many_due(user)
    s = post(client, "/api/learning/sessions", {"kind": "pick", "lesson": "L03"}).json()
    i = s["pos"]
    while not solve(client, s["id"], i).json()["finished"]:
        i = LearnSession.objects.get(id=s["id"]).pos
    assert plan(client)["kind"] == "review"  # heute schon Neues gelernt


def test_pick_resumes_open_session(client, user):
    a = post(client, "/api/learning/sessions", {"kind": "pick", "lesson": "L03"}).json()
    b = post(client, "/api/learning/sessions", {"kind": "pick", "lesson": "L03"}).json()
    assert a["id"] == b["id"]


def test_pick_rejects_done_or_unknown_lessons(client, user):
    learned(user, "L01", 1)
    assert post(client, "/api/learning/sessions", {"kind": "pick", "lesson": "L01"}).status_code == 409
    assert post(client, "/api/learning/sessions", {"kind": "pick", "lesson": "L99"}).status_code == 404


def test_pick_of_lesson_with_open_daily_session_resumes_it(client, user):
    """Regression (Review): „Jetzt lernen“ bei der angefangenen Tageslektion baute eine zweite Sitzung."""
    daily = post(client, "/api/learning/sessions").json()
    assert daily["kind"] == "lesson"
    solve(client, daily["id"], 0)
    pick = post(client, "/api/learning/sessions", {"kind": "pick", "lesson": daily["lesson"]["id"]}).json()
    assert pick["id"] == daily["id"] and pick["pos"] == 1
    assert LearnSession.objects.filter(user=user, finished_at__isnull=True).count() == 1
