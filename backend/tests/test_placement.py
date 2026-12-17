"""Einstufung: die erste falsche Antwort bestimmt die Startlektion."""
from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import LessonState, ReviewState
from apps.learning.services import clock, placement

from .conftest import post

DAY = date(2026, 3, 2)   # ein Montag


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


def answers_with_first_wrong(i):
    """Richtige Antworten bis Frage i, dort falsch, danach egal (None = weiß nicht)."""
    items = catalog.placement()
    out = [it["a"] for it in items]
    if i is not None:
        out[i] = 1 - items[i]["a"]
        out[i + 1:] = [None] * (len(items) - i - 1)
    return out


def user():
    return get_user_model().objects.get(username="max")


def test_new_user_needs_placement(client):
    assert client.get("/api/learning/today").json()["needs_placement"] is True


def test_questions_without_solution(client):
    qs = client.get("/api/learning/placement").json()
    assert len(qs) == 7 and qs[0]["s"] and qs[0]["o"]
    assert all("a" not in q and "lesson" not in q for q in qs)


def test_first_wrong_at_question_3_starts_with_l03(client):
    r = post(client, "/api/learning/placement", {"answers": answers_with_first_wrong(2)})
    assert r.status_code == 200, r.content
    assert r.json()["start"] == "L03" and r.json()["skipped"] == ["L01", "L02"]
    states = dict(LessonState.objects.filter(user=user()).values_list("lesson_id", "status"))
    assert states == {"L01": "skipped", "L02": "skipped"}
    rules = ReviewState.objects.filter(user=user(), item_kind="rule")
    n_srs = len(catalog.lesson("L01")["srs"]) + len(catalog.lesson("L02")["srs"])
    assert rules.count() == n_srs and {r.item_id.split(":")[0] for r in rules} == {"L01", "L02"}
    # Review: Regelkarten verteilt (höchstens RULES_PER_DAY pro Tag ab morgen), keine Wörter auf einmal
    per_day = {}
    for r in rules:
        d = clock.local_date(r.due)
        per_day[d] = per_day.get(d, 0) + 1
    assert min(per_day) == DAY + timedelta(days=1) and max(per_day.values()) <= placement.RULES_PER_DAY
    assert not ReviewState.objects.filter(user=user(), item_kind="word").exists()
    assert client.get("/api/learning/today").json()["needs_placement"] is False


def test_advanced_learner_gets_new_lesson_every_day(client, monkeypatch):
    """Regression (Review PR #9): Start bei L07 darf keine Wiederholungslawine auslösen."""
    from .test_session import solve
    state = {"d": DAY}
    monkeypatch.setattr(clock, "today", lambda: state["d"])
    post(client, "/api/learning/placement", {"answers": answers_with_first_wrong(6)})
    for k in range(1, 4):
        state["d"] = DAY + timedelta(days=k)
        plan = client.get("/api/learning/today").json()["plan"]
        assert plan["kind"] in ("lesson", "review") and plan["due"] <= 45
        if k == 1:
            assert plan["kind"] == "lesson" and plan["lesson"]["id"] == "L07"
        s = post(client, "/api/learning/sessions").json()
        i = s["pos"]
        while not (r := solve(client, s["id"], i).json())["finished"]:
            i = r["next"]


def test_all_correct_skips_everything(client):
    r = post(client, "/api/learning/placement", {"answers": answers_with_first_wrong(None)})
    assert r.json()["start"] is None and len(r.json()["skipped"]) == 7


def test_first_answer_wrong_starts_at_beginning(client):
    r = post(client, "/api/learning/placement", {"answers": answers_with_first_wrong(0)})
    assert r.json() == {"start": "L01", "skipped": []}
    assert not ReviewState.objects.filter(user=user()).exists()


def test_wrong_number_of_answers(client):
    assert post(client, "/api/learning/placement", {"answers": [0, 1]}).status_code == 422


def test_answer_out_of_range(client):
    a = answers_with_first_wrong(0)
    a[0] = 7
    assert post(client, "/api/learning/placement", {"answers": a}).status_code == 422


def test_second_placement_rejected(client):
    assert post(client, "/api/learning/placement", {"answers": answers_with_first_wrong(0)}).status_code == 200
    assert post(client, "/api/learning/placement", {"answers": answers_with_first_wrong(3)}).status_code == 409


def test_placement_needs_login(db):
    from django.test import Client
    assert Client().get("/api/learning/placement").status_code == 401
