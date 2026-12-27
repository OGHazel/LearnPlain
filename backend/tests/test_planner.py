"""Tagesplan: Lektion, Festigen, Wiederholung, Nachprüfung und Wochenziel."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import DayLog, LearnerProfile, LearnSession, LessonState, ReviewState
from apps.learning.services import clock

MONDAY = date(2026, 3, 2)


@pytest.fixture
def day(monkeypatch):
    """Steuerbarer Kalendertag; Start: Montag."""
    state = {"d": MONDAY}
    monkeypatch.setattr(clock, "today", lambda: state["d"])
    return state


@pytest.fixture
def placed(client, day):
    user = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=user, placed_on=MONDAY)
    return user


def today(client):
    return client.get("/api/learning/today").json()


def learn(user, lid, on):
    """Eine Tageslektion abgeschlossen: Sitzung, Lektion und Lerntag wie nach finish()."""
    LearnSession.objects.create(
        user=user, day=on, kind="lesson", lesson_id=lid, tasks=[], finished_at=clock.start_of(on)
    )
    LessonState.objects.create(user=user, lesson_id=lid, status=LessonState.LEARNED, day=on)
    DayLog.objects.get_or_create(user=user, day=on)


def make_due(user, n, kind="rule"):
    ReviewState.objects.bulk_create(
        [
            ReviewState(user=user, item_kind=kind, item_id=f"X:{i}", skill="rule", due=clock.start_of(clock.today()))
            for i in range(n)
        ]
    )


def test_first_lesson_without_warmup(client, placed):
    t = today(client)
    assert t["needs_placement"] is False and t["done"] is False and t["day_no"] == 1
    p = t["plan"]
    assert p["kind"] == "lesson" and p["lesson"]["id"] == "L01" and p["chapters"] == ["neu", "practice", "apply"]
    assert p["due"] == 0 and 0 < p["new_words"] <= 8
    assert "Artikel und Genus" in p["label"]


def test_done_after_learning_today_and_next_lesson_tomorrow(client, placed, day):
    learn(placed, "L01", MONDAY)
    make_due(placed, 3)
    t = today(client)
    assert t["done"] is True
    day["d"] = MONDAY + timedelta(days=1)
    t = today(client)
    assert t["done"] is False and t["plan"]["lesson"]["id"] == "L02"
    assert t["plan"]["chapters"] == ["warm", "neu", "practice", "apply"] and t["plan"]["due"] == 3


def test_skipped_lessons_are_not_planned(client, placed):
    LessonState.objects.create(user=placed, lesson_id="L01", status=LessonState.SKIPPED, day=MONDAY)
    assert today(client)["plan"]["lesson"]["id"] == "L02"


def test_too_many_due_cards_only_review(client, placed):
    make_due(placed, 46)
    p = today(client)["plan"]
    assert p["kind"] == "review" and p["chapters"] == ["warm", "practice", "apply"]
    assert p["due"] == 15  # 46 fällig, so viele Regelkarten nimmt die Sitzung (sperren tun alle 46)


def test_cards_due_later_today_count_but_tomorrow_not(client, placed):
    ReviewState.objects.create(
        user=placed, item_kind="word", item_id="mesa", skill="produce", due=clock.start_of(MONDAY) + timedelta(hours=23)
    )
    ReviewState.objects.create(
        user=placed,
        item_kind="word",
        item_id="libro",
        skill="recognize",
        due=clock.start_of(MONDAY + timedelta(days=1)),
    )
    t = today(client)
    assert t["plan"]["due"] == 1 and t["due_tomorrow"] == 2


def test_consolidate_before_new_lesson(client, placed):
    learn(placed, "L01", MONDAY - timedelta(days=1))
    placed.learner.consolidate = "L01"
    placed.learner.save()
    p = today(client)["plan"]
    assert p["kind"] == "consolidate" and p["lesson"]["id"] == "L01" and p["chapters"] == ["practice", "apply"]


def test_check_due_seven_days_after_last_lesson(client, placed, day):
    for L in catalog.lessons():
        learn(placed, L["id"], MONDAY - timedelta(days=7))
    placed.learner.check_after = MONDAY
    placed.learner.save()
    p = today(client)["plan"]
    assert p["kind"] == "check" and p["lesson"]["id"] == "C01" and p["chapters"] == ["check"]
    placed.learner.check_passed = True
    placed.learner.save()
    assert today(client)["plan"]["kind"] == "review"


def test_check_not_yet_due(client, placed):
    for L in catalog.lessons():
        learn(placed, L["id"], MONDAY - timedelta(days=2))
    placed.learner.check_after = MONDAY + timedelta(days=5)
    placed.learner.save()
    assert today(client)["plan"]["kind"] == "review"


def test_week_goal_counts_monday_to_sunday(client, placed, day):
    DayLog.objects.create(user=placed, day=MONDAY - timedelta(days=1))  # Sonntag der Vorwoche
    DayLog.objects.create(user=placed, day=MONDAY)
    DayLog.objects.create(user=placed, day=MONDAY + timedelta(days=2))
    day["d"] = MONDAY + timedelta(days=3)  # Donnerstag
    w = today(client)["week"]
    assert w["goal"] == 5 and w["count"] == 2
    assert [d["learned"] for d in w["days"]] == [True, False, True, False, False, False, False]
    assert [d["today"] for d in w["days"]].index(True) == 3


def test_lessons_with_status_for_map(client, placed):
    LessonState.objects.create(user=placed, lesson_id="L01", status=LessonState.SKIPPED, day=MONDAY)
    learn(placed, "L02", MONDAY)
    data = client.get("/api/learning/lessons").json()
    assert [x["id"] for x in data] == [L["id"] for L in catalog.lessons()]  # Aufgabe 10: alle, nicht nur 7
    assert [x["status"] for x in data[:4]] == ["skipped", "learned", "next", "open"]
    assert data[0]["cluster"] == "A1-K1" and data[0]["title"] and data[0]["can"]
