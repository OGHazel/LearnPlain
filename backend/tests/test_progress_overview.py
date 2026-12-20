"""Fortschritt (Kann-Sätze, Spickzettel, Gedächtnis-Stufen, Baustellen), Reparatur-Sitzung, Tempo-Runde
und Zeitraffer des echten Planers auf einer Kopie."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import DayLog, ErrorLog, LearnerProfile, LearnSession, LessonState, ReviewState, ScenarioState
from apps.learning.services import clock, reviews, speed

from .conftest import post
from .test_session import solve

DAY = date(2026, 3, 2)


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "_base_today", lambda: DAY)


@pytest.fixture
def user(client):
    u = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=u, placed_on=DAY - timedelta(days=10))
    for lid, st in (("L01", "learned"), ("L02", "learned"), ("L03", "skipped")):
        LessonState.objects.create(user=u, lesson_id=lid, status=st, day=DAY - timedelta(days=5))
    return u


def overview(client):
    r = client.get("/api/progress/overview")
    assert r.status_code == 200, r.content
    return r.json()


def errors(user, code, n, days_ago=1):
    s = LearnSession.objects.create(user=user, day=DAY - timedelta(days=days_ago), kind="review")
    for _ in range(n):
        ErrorLog.objects.create(user=user, code=code, day=DAY - timedelta(days=days_ago), session=s)


# ---------- Übersicht ----------


def test_can_statements_from_lessons_and_scenarios(client, user):
    ScenarioState.objects.create(user=user, scenario_id="A1-K1-S2", unit=4, done_on=DAY)
    can = overview(client)["can"]
    texts = [c["text"] for c in can]
    assert catalog.lesson("L01")["can"] in texts and catalog.lesson("L03")["can"] in texts
    assert catalog.scenario("A1-K1-S2")["can"] in texts
    assert next(c for c in can if c["text"] == catalog.lesson("L03")["can"])["placed"] is True


def test_cheat_sheet_for_done_lessons(client, user):
    cheat = overview(client)["cheat"]
    assert [c["id"] for c in cheat] == ["L01", "L02", "L03"]
    assert cheat[0]["merk"] == catalog.lesson("L01")["merk"] and cheat[0]["title"]


def test_memory_stages_by_interval(client, user):
    for k, iv in enumerate([0, 1, 3, 10, 30, 40]):
        ReviewState.objects.create(user=user, item_kind="word", item_id=f"w{k}", interval=iv)
    assert overview(client)["memory"] == {"neu": 2, "waechst": 1, "sitzt": 1, "fest": 2, "total": 6}


def test_sites_from_last_14_days(client, user):
    errors(user, "SE", 3)
    errors(user, "GEN", 1)
    errors(user, "PER", 5, days_ago=20)  # zu alt
    sites = overview(client)["sites"]
    assert sites == [{"code": "SE", "label": "ser oder estar", "count": 3, "repairable": False}]  # L01–L03 üben SE nicht


def test_numbers(client, user):
    DayLog.objects.create(user=user, day=DAY - timedelta(days=1))
    DayLog.objects.create(user=user, day=DAY)
    LearnSession.objects.create(user=user, day=DAY, kind="lesson", stats={"right": 6, "total": 8})
    n = overview(client)["numbers"]
    assert n["days"] == 2 and n["rate"] == 75 and n["speed"] is None


# ---------- Reparatur ----------


def test_repair_session_practices_one_code_from_done_lessons(client, user):
    errors(user, "GEN", 3)
    s = post(client, "/api/learning/sessions", {"kind": "repair", "code": "GEN"}).json()
    assert s["kind"] == "repair" and s["repair"] == {"code": "GEN", "label": "Genus und Artikel"}
    tasks = LearnSession.objects.get(id=s["id"]).tasks
    assert 3 <= len(tasks) <= 12
    done = {"L01", "L02", "L03"}
    assert all(t["item"].get("code") == "GEN" and t.get("lk") in done for t in tasks)
    i = 0
    while not (r := solve(client, s["id"], i).json())["finished"]:
        i = r["next"]
    assert DayLog.objects.filter(user=user, day=DAY).exists()
    # zählt nicht als Tagessitzung
    assert post(client, "/api/learning/sessions").status_code == 200


def test_repair_without_material_is_409(client, user):
    assert post(client, "/api/learning/sessions", {"kind": "repair", "code": "PP"}).status_code == 409


def _learn_words(user, ids):
    for wid in ids:
        ReviewState.objects.create(user=user, item_kind="word", item_id=wid, due=DAY)


def test_repair_lex_uses_learned_words_when_lessons_have_too_little(client, user):
    """LEX-Fehler entstehen bei Vokabeln und Szenarien; L01–L03 haben keine LEX-Aufgaben.
    Reparieren übt dann gelernte Wörter, statt mit 409 abzubrechen."""
    _learn_words(user, ["hola", "buenos_dias", "adios", "por_favor", "gracias"])
    errors(user, "LEX", 3)
    r = post(client, "/api/learning/sessions", {"kind": "repair", "code": "LEX"})
    assert r.status_code == 200, r.content
    tasks = LearnSession.objects.get(id=r.json()["id"]).tasks
    assert len(tasks) >= 3
    assert {t["type"] for t in tasks} <= {"choice", "type", "vmc", "vtype"}
    assert any(t["type"] in ("vmc", "vtype") for t in tasks)


def test_repair_ort_types_learned_words_with_accents(client, user):
    _learn_words(user, ["adios", "buenos_dias", "por_favor", "hasta_manana", "que_tal", "cafe"])
    errors(user, "ORT", 3)
    r = post(client, "/api/learning/sessions", {"kind": "repair", "code": "ORT"})
    assert r.status_code == 200, r.content
    tasks = LearnSession.objects.get(id=r.json()["id"]).tasks
    assert len(tasks) >= 3 and all(t["type"] in ("type", "vtype") for t in tasks)
    words = catalog.words()
    for t in tasks:
        if t["type"] == "vtype":
            assert any(c in words[t["item"]["id"]]["es"] for c in "áéíóúñü¿¡")


def test_repair_includes_practice_of_started_scenarios(client, user):
    sc = catalog.scenarios()[0]
    ScenarioState.objects.create(user=user, scenario_id=sc["id"], unit=2)
    codes = [x["code"] for u in sc["units"] if u["kind"] == "practice" for x in u.get("choice", []) + u.get("type", [])]
    code = max(set(codes), key=codes.count)
    errors(user, code, 3)
    s = post(client, "/api/learning/sessions", {"kind": "repair", "code": code}).json()
    tasks = LearnSession.objects.get(id=s["id"]).tasks
    assert any(t.get("lk") == sc["id"] for t in tasks)


def test_sites_say_whether_repair_has_material(client, user):
    errors(user, "GEN", 3)
    errors(user, "PP", 3)
    sites = {s["code"]: s for s in overview(client)["sites"]}
    assert sites["GEN"]["repairable"] is True
    assert sites["PP"]["repairable"] is False


def test_repair_unknown_code_422(client, user):
    assert post(client, "/api/learning/sessions", {"kind": "repair", "code": "XYZ"}).status_code == 422


# ---------- Tempo-Runde ----------


def test_speed_round_grades_on_server(client, user):
    r = post(client, "/api/learning/speed")
    assert r.status_code == 200, r.content
    rd = r.json()
    assert len(rd["items"]) >= 10 and all("a" not in it for it in rd["items"]) and rd["seconds"] == 45
    sol = speed.solutions(rd["id"])
    ans = [sol[k] if k < 9 else (sol[k] + 1) % len(rd["items"][k]["o"]) for k in range(12)]
    res = post(client, f"/api/learning/speed/{rd['id']}", {"answers": ans}).json()
    assert res["correct"] == 9 and res["total"] == 12 and res["per_min"] == 12 and res["prev"] is None
    # zweite Runde vergleicht mit der ersten
    rd2 = post(client, "/api/learning/speed").json()
    res2 = post(client, f"/api/learning/speed/{rd2['id']}", {"answers": speed.solutions(rd2["id"])[:3]}).json()
    assert res2["prev"] == 12 and res2["per_min"] == 4
    assert overview(client)["numbers"]["speed"] == 4


def test_speed_round_only_once(client, user):
    rd = post(client, "/api/learning/speed").json()
    assert post(client, f"/api/learning/speed/{rd['id']}", {"answers": []}).status_code == 200
    assert post(client, f"/api/learning/speed/{rd['id']}", {"answers": []}).status_code == 409


def test_speed_needs_two_lessons(client, user):
    LessonState.objects.filter(user=user).exclude(lesson_id="L01").delete()
    assert post(client, "/api/learning/speed").status_code == 409


def test_speed_answers_validated(client, user):
    rd = post(client, "/api/learning/speed").json()
    assert post(client, f"/api/learning/speed/{rd['id']}", {"answers": [99]}).status_code == 422


# ---------- Zeitraffer ----------


def snapshot(user):
    return (
        sorted(ReviewState.objects.filter(user=user).values_list("item_id", "skill", "interval", "due")),
        sorted(LessonState.objects.filter(user=user).values_list("lesson_id", "status")),
        DayLog.objects.filter(user=user).count(),
        LearnerProfile.objects.get(user=user).consolidate,
        LearnSession.objects.filter(user=user).count(),
    )


def test_simulation_runs_real_planner_and_changes_nothing(client, user):
    reviews.add_new(user, "rule", "L01:0", reviews.RULE, clock.day_offset(0))
    before = snapshot(user)
    r = client.get("/api/learning/simulation?days=21")
    assert r.status_code == 200, r.content
    sim = r.json()
    rows = sim["days"]
    assert len(rows) == 21 and [x["day"] for x in rows] == list(range(1, 22))
    assert all(x["rest"] for x in rows if x["day"] % 7 == 0)
    learned = [x for x in rows if x.get("kind") == "lesson"]
    nxt = next(L["id"] for L in catalog.lessons() if L["id"] not in ("L01", "L02", "L03"))
    assert learned and learned[0]["lesson"] == nxt  # nächste offene Lektion nach L01–L03 (Kursreihenfolge)
    assert set(sim["memory"]) == {"neu", "waechst", "sitzt", "fest", "total"}
    assert snapshot(user) == before


def test_simulation_days_limited(client, user):
    assert client.get("/api/learning/simulation?days=400").status_code == 422


def test_speed_counts_the_real_time(client, user):
    """Regression (Review Aufgabe 5): eine Runde nach 10 Minuten zählte wie nach 45 Sekunden."""
    from django.utils import timezone

    from apps.learning.models import SpeedRun

    rd = post(client, "/api/learning/speed").json()
    SpeedRun.objects.filter(id=rd["id"]).update(created=timezone.now() - timedelta(seconds=90))
    res = post(client, f"/api/learning/speed/{rd['id']}", {"answers": speed.solutions(rd["id"])[:12]}).json()
    assert res["correct"] == 12 and res["per_min"] == 8  # 12 richtige in 90 s, nicht in 45 s
