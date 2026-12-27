"""Einstufung Frage für Frage (Aufgabe 17, Regel von Maurice): je Lektion eine Frage und danach zwei weitere,
egal ob richtig oder falsch. „Weiß ich nicht“ oder zweimal hintereinander falsch beendet die Lektion, sie
gilt als nicht gekonnt. Erkannt ist eine Lektion mit mindestens zwei richtigen Antworten."""

from collections import Counter
from datetime import date, timedelta
from types import SimpleNamespace

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import LessonState, ReviewState
from apps.learning.services import clock, placement

from .conftest import post, run_placement

DAY = date(2026, 3, 2)  # ein Montag
NEXT = "/api/learning/placement/next"
PLACE = "/api/learning/placement"


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


@pytest.fixture
def a1_only(db, monkeypatch):
    """Bis 15 Lektionen fragt der Schnelldurchlauf alle ab; darüber streut er."""
    lessons, items = catalog.lessons(), catalog.placement()
    a1 = [L for L in lessons if L["cluster"].startswith("A1-")]
    ids = {L["id"] for L in a1}
    monkeypatch.setattr(catalog, "lessons", lambda: a1)
    monkeypatch.setattr(catalog, "placement", lambda: [it for it in items if it["lesson"] in ids])


def user():
    return get_user_model().objects.get(username="max")


def script(**lessons):
    """Je Lektion eine Folge aus r (richtig), f (falsch), w (weiß ich nicht); alle anderen richtig."""
    val = {"r": True, "f": False, "w": None}
    return lambda it, k: val[lessons.get(it["lesson"], "rrr")[k]]


def count(asked, lesson):
    return sum(it["lesson"] == lesson for it in asked)


def test_new_user_needs_placement(client):
    assert client.get("/api/learning/today").json()["needs_placement"] is True


@pytest.mark.parametrize(
    ("answers", "recognized"),
    [
        ("rrr", True),  # auch nach zwei richtigen kommt die dritte Frage
        ("rrf", True),
        ("rfr", True),
        ("frr", True),
        ("rff", False),  # zweimal hintereinander falsch
        ("ff", False),  # sofort abgebrochen
        ("w", False),  # weiß ich nicht: sofort abgebrochen
        ("rw", False),
        ("fw", False),
        ("rrw", False),
    ],
)
def test_one_lesson_needs_two_right_answers(client, a1_only, answers, recognized):
    r, asked = run_placement(client, script(L02=answers))
    assert r.status_code == 200, r.content
    assert count(asked, "L02") == len(answers)
    assert ("L02" in r.json()["recognized"]) is recognized
    assert r.json()["start"] == (None if recognized else "L02")


def test_question_shows_no_solution(client):
    body = post(client, NEXT, {"answers": {}}).json()
    assert set(body["question"]) == {"id", "s", "o"}
    assert (body["lesson"], body["lessons"], body["number"], body["per_lesson"]) == (1, 15, 1, 3)


def test_options_are_shuffled_but_stay_put(client):
    """Die richtige Antwort steht in der Quelle fast immer vorn; angezeigt wird gemischt, beim Neuladen gleich."""
    places: Counter[int] = Counter()
    learners = [SimpleNamespace(id=n) for n in range(1, 51)]  # feste Nutzer: das Ergebnis hängt nicht am Zufall
    for it in catalog.placement():
        for u in learners:
            shown = placement.shown_options(u, it)
            assert sorted(shown) == sorted(it["o"]) and shown == placement.shown_options(u, it)
            places[shown.index(it["o"][it["a"]])] += 1
    total = sum(places.values())
    assert len(places) == 3 and all(0.3 < n / total < 0.37 for n in places.values())  # drei Plätze, gleich oft


def test_quick_run_ends_after_two_unknown_lessons_in_a_row(client):
    r, asked = run_placement(client, lambda it, k: None)
    assert len(asked) == 2 and r.json() == {"recognized": [], "start": "L01"}
    assert not ReviewState.objects.filter(user=user()).exists()
    # Nur Gefragtes gilt als geprüft, alles andere bekommt später seinen Einstiegs-Check
    assert user().learner.tested == sorted({it["lesson"] for it in asked})


def test_quick_run_goes_on_after_a_single_gap(client):
    ids = [L["id"] for L in catalog.lessons()]
    r, asked = run_placement(client, script(L01="ff"))
    assert len({it["lesson"] for it in asked}) == 15
    assert "L01" not in r.json()["recognized"] and ids[-1] in r.json()["recognized"]


def test_quick_run_spreads_over_the_whole_course(client):
    """15 Lektionen von der ersten bis zur letzten, gleichmäßig verteilt."""
    ids = [L["id"] for L in catalog.lessons()]
    assert len(ids) > placement.QUICK_LESSONS == 15
    _, asked = run_placement(client, lambda it, k: True)
    order = list(dict.fromkeys(it["lesson"] for it in asked))
    pos = [ids.index(x) for x in order]
    assert len(order) == 15 and pos == sorted(pos) and pos[0] == 0 and pos[-1] == len(ids) - 1
    gaps = [b - a for a, b in zip(pos, pos[1:], strict=False)]
    assert max(gaps) - min(gaps) <= 1
    assert len(asked) == 45


def test_each_lesson_is_decided_on_its_own(client, a1_only):
    r, _ = run_placement(client, script(L03="ff", L05="w"))
    body = r.json()
    assert body["recognized"] == [L["id"] for L in catalog.lessons() if L["id"] not in ("L03", "L05")]
    assert body["start"] == "L03"
    states = dict(LessonState.objects.filter(user=user()).values_list("lesson_id", "status"))
    assert states == {k: "skipped" for k in body["recognized"]}
    # Regelkarten erkannter Lektionen kommen verteilt ab morgen in die Wiederholung, keine Wörter
    rules = ReviewState.objects.filter(user=user(), item_kind="rule")
    assert {r.item_id.split(":")[0] for r in rules} == set(body["recognized"])
    per_day: dict[date, int] = {}
    for x in rules:
        d = clock.local_date(x.due)
        per_day[d] = per_day.get(d, 0) + 1
    assert min(per_day) == DAY + timedelta(days=1) and max(per_day.values()) <= placement.RULES_PER_DAY
    assert not ReviewState.objects.filter(user=user(), item_kind="word").exists()
    assert client.get("/api/learning/today").json()["needs_placement"] is False


def test_advanced_learner_gets_new_lesson_every_day(client, a1_only, monkeypatch):
    """Regression (Review PR #9): Einstieg bei L07 darf keine Wiederholungslawine auslösen."""
    from .test_session import solve

    state = {"d": DAY}
    monkeypatch.setattr(clock, "today", lambda: state["d"])
    run_placement(client, script(L07="ff"))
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


def test_all_correct_recognizes_everything_and_schedules_check(client, a1_only):
    r, _ = run_placement(client, lambda it, k: True)
    assert r.json()["start"] is None and len(r.json()["recognized"]) == len(catalog.lessons())
    assert user().learner.check_after == DAY + timedelta(days=placement.CHECK_DELAY_DAYS)


def test_place_needs_a_finished_test(client):
    q = post(client, NEXT, {"answers": {}}).json()["question"]
    assert post(client, PLACE, {"answers": {}}).status_code == 422
    assert post(client, PLACE, {"answers": {q["id"]: 0}}).status_code == 422
    assert not hasattr(user(), "learner")


def test_answers_must_follow_the_asked_questions(client):
    first = catalog.placement()[0]["id"]
    for bad in ({"L01-99": 0}, {"L38-1": 0}, {first: 7}, {first: -1}):
        assert post(client, NEXT, {"answers": bad}).status_code == 422, bad
        assert post(client, PLACE, {"answers": bad}).status_code == 422, bad


def test_second_quick_run_rejected(client):
    r, _ = run_placement(client, lambda it, k: None)
    assert r.status_code == 200
    r, _ = run_placement(client, lambda it, k: None)
    assert r.status_code == 409


def test_retest_asks_every_open_lesson_and_recognizes_more(client, a1_only):
    run_placement(client, script(L03="ff", L05="ff"))
    r, asked = run_placement(client, script(L05="ff"), mode="open")
    assert list(dict.fromkeys(it["lesson"] for it in asked)) == ["L03", "L05"]
    assert r.status_code == 200, r.content
    assert r.json() == {"recognized": ["L03"], "start": "L05"}
    assert LessonState.objects.get(user=user(), lesson_id="L03").status == "skipped"


def test_retest_does_not_stop_early(client, a1_only):
    """Die Wiederholung soll alle offenen Lektionen prüfen, auch nach mehreren Lücken."""
    run_placement(client, lambda it, k: None)
    _, asked = run_placement(client, lambda it, k: None, mode="open")
    assert len(asked) == len(catalog.lessons())


def test_retest_leaves_learned_lessons_alone(client, a1_only):
    run_placement(client, script(L01="ff"))
    LessonState.objects.create(user=user(), lesson_id="L01", status=LessonState.LEARNED, day=DAY)
    assert post(client, NEXT, {"mode": "open", "answers": {}}).json()["question"] is None


def test_retest_needs_quick_run_first(client):
    assert post(client, PLACE, {"mode": "open", "answers": {}}).status_code == 409


def test_unknown_mode(client):
    assert post(client, NEXT, {"mode": "alles", "answers": {}}).status_code == 422


def test_placement_needs_login(db):
    from django.test import Client

    assert Client().post(NEXT, "{}", content_type="application/json").status_code in (401, 403)
