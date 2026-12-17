"""Abschluss einer Sitzung: Lektion gelernt, Karten und Wörter angelegt, Lerntag, Festigen, Nachprüfung."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import DayLog, LearnerProfile, LearnSession, LessonState, ReviewState
from apps.learning.services import clock

from .conftest import post
from .test_session import answer, server_task, solve, start

MONDAY = date(2026, 3, 2)


@pytest.fixture
def day(monkeypatch):
    state = {"d": MONDAY}
    monkeypatch.setattr(clock, "today", lambda: state["d"])
    return state


@pytest.fixture
def placed(client, day):
    user = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=user, placed_on=MONDAY)
    return user


def run(client, s, wrong_practice=False, wrong_check=0):
    """Spielt eine Sitzung bis zum Ende; gibt das letzte Antwort-JSON zurück."""
    sid, i, last = s["id"], s["pos"], None
    while True:
        t = server_task(sid, i)
        if wrong_practice and t["ch"] == "practice" and t["type"] in ("type", "vtype"):
            while not (last := answer(client, sid, i, {"text": "xxx"}).json())["done"]:
                pass
        elif wrong_check and t["ch"] == "check" and t["type"] == "choice":
            wrong_check -= 1
            last = answer(client, sid, i, {"o": 1 - t["item"]["a"] if t["item"]["a"] < 2 else 0}).json()
        else:
            last = solve(client, sid, i).json()
        if last["finished"]:
            return last
        i = last["next"]


def test_finishing_lesson_one(client, placed):
    s = start(client)
    intro = next(t for t in s["tasks"] if t["type"] == "vintro")["item"]["words"]
    res = run(client, s)
    r = res["result"]
    assert r["pct"] == 100 and r["can"] == catalog.lesson("L01")["can"] and r["top_error"] is None
    n_srs = len(catalog.lesson("L01")["srs"])
    assert r["new_cards"] == n_srs + len(intro)
    assert LessonState.objects.get(user=placed, lesson_id="L01").status == "learned"
    rules = ReviewState.objects.filter(user=placed, item_kind="rule", item_id__regex=r"^L01:\d+$")
    assert rules.count() == n_srs and all(clock.local_date(x.due) == MONDAY + timedelta(days=1) for x in rules)
    w0 = intro[0]["id"]
    assert clock.local_date(
        ReviewState.objects.get(user=placed, item_id=w0, skill="produce").due
    ) == MONDAY + timedelta(days=1)
    assert clock.local_date(
        ReviewState.objects.get(user=placed, item_id=w0, skill="recognize").due
    ) == MONDAY + timedelta(days=2)
    assert DayLog.objects.filter(user=placed, day=MONDAY).exists()
    assert LearnSession.objects.get(id=s["id"]).finished_at is not None
    assert client.get("/api/learning/today").json()["done"] is True
    assert post(client, "/api/learning/sessions").status_code == 409


def test_low_practice_leads_to_consolidation_next_day(client, placed, day):
    res = run(client, start(client), wrong_practice=True)
    assert res["result"]["consolidate"] is True and res["result"]["top_error"]["count"] >= 1
    day["d"] = MONDAY + timedelta(days=1)
    p = client.get("/api/learning/today").json()["plan"]
    assert p["kind"] == "consolidate" and p["lesson"]["id"] == "L01"
    res = run(client, start(client))
    assert res["result"]["consolidate"] is False
    day["d"] = MONDAY + timedelta(days=2)
    assert client.get("/api/learning/today").json()["plan"]["lesson"]["id"] == "L02"


def test_last_lesson_schedules_check_in_seven_days(client, placed):
    for L in catalog.lessons()[:-1]:
        LessonState.objects.create(user=placed, lesson_id=L["id"], status="skipped", day=MONDAY)
    run(client, start(client))
    assert LearnerProfile.objects.get(user=placed).check_after == MONDAY + timedelta(days=7)


@pytest.mark.parametrize("wrong,passed", [(1, True), (3, False)])
def test_check_needs_85_percent(client, placed, day, wrong, passed):
    for L in catalog.lessons():
        LessonState.objects.create(user=placed, lesson_id=L["id"], status="learned", day=MONDAY - timedelta(days=8))
    placed.learner.check_after = MONDAY
    placed.learner.save()
    res = run(client, start(client), wrong_check=wrong)
    prof = LearnerProfile.objects.get(user=placed)
    assert res["result"]["check"]["passed"] is passed and prof.check_passed is passed
    if not passed:
        assert prof.check_after == MONDAY + timedelta(days=7)


def test_writing_with_missing_requirement_still_completes(client, placed):
    s = start(client)
    sid = s["id"]
    i = s["pos"]
    while server_task(sid, i)["type"] != "write":
        i = solve(client, sid, i).json()["next"]
    r = answer(client, sid, i, {"text": "Mi calle es bonita. Es grande."}).json()
    labels = {c["label"]: c["ok"] for c in r["feedback"]["checks"]}
    assert labels["„hay“ benutzt"] is False and r["done"] is False and r["feedback"]["model"]
    r = answer(client, sid, i, {"self": ["GEN"]}).json()
    assert r["done"] is True and r["finished"] is True
