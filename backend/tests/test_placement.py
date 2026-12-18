"""Einstufung im Schnelldurchlauf: 15 ausgewählte Fragen ab Lektion 1, jede Lektion wird einzeln
entschieden. Der Test lässt sich später mit allen offenen Fragen wiederholen."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import LessonState, ReviewState
from apps.learning.services import clock, placement

from .conftest import post

DAY = date(2026, 3, 2)  # ein Montag


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


@pytest.fixture(autouse=True)
def a1_only(db, monkeypatch):
    """Die Tests hier beschreiben das Verfahren bis 15 Lektionen (jede Lektion einzeln entschieden). Seit
    Aufgabe 10 hat der Kurs mehr Lektionen und streut; darum laufen sie auf dem A1-Ausschnitt. Die Streuung
    prüfen die Tests mit fake_catalog und test_real_course_spreads."""
    lessons, items = catalog.lessons(), catalog.placement()
    a1 = [L for L in lessons if L["cluster"].startswith("A1-")]
    ids = {L["id"] for L in a1}
    monkeypatch.setattr(catalog, "lessons", lambda: a1)
    monkeypatch.setattr(catalog, "placement", lambda: [it for it in items if it["lesson"] in ids])


def user():
    return get_user_model().objects.get(username="max")


def solutions():
    return {it["id"]: it for it in catalog.placement()}


def answer(qs, wrong_lessons=(), skip_lessons=()):
    """Antworten auf die gestellten Fragen: richtig, außer in wrong_lessons (falsch) bzw. skip_lessons (weiß nicht)."""
    sol = solutions()
    out = {}
    for q in qs:
        it = sol[q["id"]]
        out[q["id"]] = (
            None if it["lesson"] in skip_lessons else (1 - it["a"] if it["lesson"] in wrong_lessons else it["a"])
        )
    return out


def quick(client):
    return client.get("/api/learning/placement").json()


def test_new_user_needs_placement(client):
    assert client.get("/api/learning/today").json()["needs_placement"] is True


def test_quick_run_asks_15_questions_from_lesson_1_on(client):
    qs = quick(client)
    assert len(qs) == placement.QUICK_COUNT == 15
    assert all(q["id"] and q["s"] and q["o"] for q in qs)
    assert all("a" not in q and "lesson" not in q for q in qs)
    sol = solutions()
    seqs = [catalog.lesson(sol[q["id"]]["lesson"])["seq"] for q in qs]
    assert seqs == sorted(seqs) and sol[qs[0]["id"]]["lesson"] == "L01"
    # gleichmäßig verteilt: jede Lektion kommt vor, keine mehr als einmal öfter als eine andere
    per = {}
    for q in qs:
        per[sol[q["id"]]["lesson"]] = per.get(sol[q["id"]]["lesson"], 0) + 1
    assert set(per) == {L["id"] for L in catalog.lessons()} and max(per.values()) - min(per.values()) <= 1


def fake_catalog(monkeypatch, n_lessons):
    lessons = [{"id": f"L{k:02d}", "seq": k} for k in range(1, n_lessons + 1)]
    items = [
        {"id": f"L{k:02d}-{j}", "lesson": f"L{k:02d}", "s": "x", "o": ["a", "b"], "a": 0}
        for k in range(1, n_lessons + 1)
        for j in range(1, 4)
    ]
    monkeypatch.setattr(catalog, "lessons", lambda: lessons)
    monkeypatch.setattr(catalog, "placement", lambda: items)


def test_quick_run_spreads_over_all_lessons_when_there_are_more_than_15(db, monkeypatch):
    """Aufgabe 9: Bei 37 Lektionen fragte der Schnelldurchlauf nur L01–L15 ab, alles ab B1 blieb
    unerreichbar. Jetzt je eine Frage aus 15 gleichmäßig verteilten Lektionen, erste und letzte dabei."""
    fake_catalog(monkeypatch, 37)
    picked = placement.items(None, "quick")
    lessons = [it["lesson"] for it in picked]
    assert len(picked) == 15 and len(set(lessons)) == 15
    assert lessons[0] == "L01" and lessons[-1] == "L37" and lessons == sorted(lessons)
    gaps = [int(b[1:]) - int(a[1:]) for a, b in zip(lessons, lessons[1:], strict=False)]
    assert max(gaps) - min(gaps) <= 1  # gleichmäßig


def test_spread_run_recognizes_only_up_to_the_first_mistake(client, monkeypatch):
    """Review Aufgabe 9: Gestreut entscheidet eine Frage mit oft zwei Optionen über eine Lektion; ein
    Glückstreffer bei L37 hinter einem Fehler bei L08 darf L37 nicht überspringen."""
    fake_catalog(monkeypatch, 37)
    qs = quick(client)
    asked = [q["id"].split("-")[0] for q in qs]
    wrong = asked[3]
    r = post(
        client, "/api/learning/placement", {"answers": {q["id"]: (1 if q["id"].startswith(wrong) else 0) for q in qs}}
    )
    assert r.status_code == 200, r.content
    assert r.json()["recognized"] == asked[:3]


def test_quick_run_with_few_lessons_still_asks_several_per_lesson(db, monkeypatch):
    fake_catalog(monkeypatch, 5)
    per: dict[str, int] = {}
    for it in placement.items(None, "quick"):
        per[it["lesson"]] = per.get(it["lesson"], 0) + 1
    assert per == {f"L{k:02d}": 3 for k in range(1, 6)}


def test_each_lesson_is_decided_on_its_own(client):
    qs = quick(client)
    r = post(client, "/api/learning/placement", {"answers": answer(qs, wrong_lessons=["L03"], skip_lessons=["L05"])})
    assert r.status_code == 200, r.content
    body = r.json()
    # Aufgabe 10: alle außer den falsch bzw. mit „weiß nicht“ beantworteten, wie viele Lektionen es auch gibt
    assert body["recognized"] == [L["id"] for L in catalog.lessons() if L["id"] not in ("L03", "L05")]
    assert body["start"] == "L03"
    states = dict(LessonState.objects.filter(user=user()).values_list("lesson_id", "status"))
    assert states == {k: "skipped" for k in body["recognized"]}
    # Regelkarten erkannter Lektionen kommen verteilt ab morgen in die Wiederholung, keine Wörter
    rules = ReviewState.objects.filter(user=user(), item_kind="rule")
    assert {r.item_id.split(":")[0] for r in rules} == set(body["recognized"])
    per_day = {}
    for r in rules:
        d = clock.local_date(r.due)
        per_day[d] = per_day.get(d, 0) + 1
    assert min(per_day) == DAY + timedelta(days=1) and max(per_day.values()) <= placement.RULES_PER_DAY
    assert not ReviewState.objects.filter(user=user(), item_kind="word").exists()
    assert client.get("/api/learning/today").json()["needs_placement"] is False


def test_advanced_learner_gets_new_lesson_every_day(client, monkeypatch):
    """Regression (Review PR #9): Einstieg bei L07 darf keine Wiederholungslawine auslösen."""
    from .test_session import solve

    state = {"d": DAY}
    monkeypatch.setattr(clock, "today", lambda: state["d"])
    post(client, "/api/learning/placement", {"answers": answer(quick(client), wrong_lessons=["L07"])})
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


def test_one_wrong_answer_keeps_the_lesson_open(client):
    qs = quick(client)
    sol = solutions()
    a = answer(qs)
    first_l01 = next(q["id"] for q in qs if sol[q["id"]]["lesson"] == "L01")
    a[first_l01] = 1 - sol[first_l01]["a"]
    body = post(client, "/api/learning/placement", {"answers": a}).json()
    assert "L01" not in body["recognized"] and body["start"] == "L01"


def test_all_correct_recognizes_everything_and_schedules_check(client):
    body = post(client, "/api/learning/placement", {"answers": answer(quick(client))}).json()
    assert body["start"] is None and len(body["recognized"]) == len(catalog.lessons())
    assert user().learner.check_after == DAY + timedelta(days=placement.CHECK_DELAY_DAYS)


def test_nothing_known_starts_at_lesson_1(client):
    qs = quick(client)
    body = post(client, "/api/learning/placement", {"answers": {q["id"]: None for q in qs}}).json()
    assert body == {"recognized": [], "start": "L01"}
    assert not ReviewState.objects.filter(user=user()).exists()


def test_answers_must_match_the_asked_questions(client):
    qs = quick(client)
    a = answer(qs)
    a.pop(qs[0]["id"])
    assert post(client, "/api/learning/placement", {"answers": a}).status_code == 422
    a = answer(qs)
    a["L01-99"] = 0
    assert post(client, "/api/learning/placement", {"answers": a}).status_code == 422


def test_answer_out_of_range(client):
    qs = quick(client)
    a = answer(qs)
    a[qs[0]["id"]] = 7
    assert post(client, "/api/learning/placement", {"answers": a}).status_code == 422


def test_second_quick_run_rejected(client):
    qs = quick(client)
    assert post(client, "/api/learning/placement", {"answers": answer(qs)}).status_code == 200
    assert post(client, "/api/learning/placement", {"answers": answer(qs)}).status_code == 409


def test_retest_asks_all_open_questions_and_recognizes_more(client):
    qs = quick(client)
    post(client, "/api/learning/placement", {"answers": answer(qs, wrong_lessons=["L03", "L05"])})
    open_qs = client.get("/api/learning/placement?mode=open").json()
    sol = solutions()
    assert {sol[q["id"]]["lesson"] for q in open_qs} == {"L03", "L05"}
    # alle Fragen dieser Lektionen, nicht nur die aus dem Schnelldurchlauf
    assert len(open_qs) == sum(1 for it in catalog.placement() if it["lesson"] in ("L03", "L05"))
    r = post(client, "/api/learning/placement", {"mode": "open", "answers": answer(open_qs, wrong_lessons=["L05"])})
    assert r.status_code == 200, r.content
    assert r.json() == {"recognized": ["L03"], "start": "L05"}
    assert LessonState.objects.get(user=user(), lesson_id="L03").status == "skipped"


def test_retest_leaves_learned_lessons_alone(client):
    qs = quick(client)
    post(client, "/api/learning/placement", {"answers": answer(qs, wrong_lessons=["L01"])})
    LessonState.objects.create(user=user(), lesson_id="L01", status=LessonState.LEARNED, day=DAY)
    sol = solutions()
    assert all(sol[q["id"]]["lesson"] != "L01" for q in client.get("/api/learning/placement?mode=open").json())


def test_retest_needs_quick_run_first(client):
    assert post(client, "/api/learning/placement", {"mode": "open", "answers": {}}).status_code == 409


def test_unknown_mode(client):
    assert client.get("/api/learning/placement?mode=alles").status_code == 422


def test_placement_needs_login(db):
    from django.test import Client

    assert Client().get("/api/learning/placement").status_code == 401


def test_real_course_spreads(client, monkeypatch):
    """Der echte Kurs hat mehr als 15 Lektionen: je eine Frage aus 15 Lektionen von der ersten bis zur letzten."""
    monkeypatch.undo()  # ohne A1-Ausschnitt
    monkeypatch.setattr(clock, "today", lambda: DAY)
    ids = [L["id"] for L in catalog.lessons()]
    assert len(ids) > placement.QUICK_COUNT
    sol = solutions()
    lessons = [sol[q["id"]]["lesson"] for q in quick(client)]
    assert len(lessons) == 15 == len(set(lessons)) and lessons[0] == ids[0] and lessons[-1] == ids[-1]
