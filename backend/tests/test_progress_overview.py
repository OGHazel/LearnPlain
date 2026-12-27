"""Fortschritt (Kann-Sätze, Spickzettel, Gedächtnis-Stufen, Baustellen), Reparatur-Sitzung, Tempo-Runde
und Zeitraffer des echten Planers auf einer Kopie."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import DayLog, ErrorLog, LearnerProfile, LearnSession, LessonState, ReviewState, ScenarioState
from apps.learning.services import clock, reviews, scenarios, speed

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
    assert len(sites) == 1 and {"code": "SE", "label": "ser oder estar", "count": 3}.items() <= sites[0].items()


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


def repair(client, user, code, wrong=0):
    """Reparatur spielen, dabei die ersten `wrong` Aufgaben falsch."""
    s = post(client, "/api/learning/sessions", {"kind": "repair", "code": code}).json()
    i = s["pos"]
    while True:
        if wrong:
            wrong -= 1
            LearnSession.objects.filter(id=s["id"]).update(stats=failed(s["id"], code))
        r = solve(client, s["id"], i).json()
        if r["finished"]:
            return r["result"]
        i = r["next"]


def failed(sid, code):
    """Ein Fehler mehr in der Statistik dieser Sitzung."""
    st = LearnSession.objects.get(id=sid).stats
    return {**st, "total": st["total"] + 1, "errors": {**st["errors"], code: st["errors"].get(code, 0) + 1}}


def test_a_successful_repair_ticks_the_site_off(client, user):
    """Baustellen verschwanden bisher erst nach 14 Tagen, egal wie oft man sie reparierte."""
    errors(user, "GEN", 3)
    errors(user, "SE", 2)
    assert repair(client, user, "GEN")["repair"] == {"done": True, "goal": 80}
    v = overview(client)
    assert [x["code"] for x in v["sites"]] == ["SE"]
    assert v["sites_done"] == [{"code": "GEN", "label": "Genus und Artikel"}]
    errors(user, "GEN", 1, days_ago=0)
    assert [x["code"] for x in overview(client)["sites"]] == ["SE"]  # ein einzelner Ausrutscher ist keine Baustelle
    errors(user, "GEN", 1, days_ago=0)
    v = overview(client)
    assert {"code": "GEN", "count": 2}.items() <= v["sites"][0].items() and v["sites_done"] == []


def test_new_errors_in_an_older_open_session_reopen_the_site(client, user):
    """Regression (Review): Ob ein Fehler neu ist, hing am Beginn seiner Sitzung, nicht am Zeitpunkt des Fehlers."""
    errors(user, "GEN", 3)
    daily = post(client, "/api/learning/sessions").json()["id"]
    repair(client, user, "GEN")
    assert overview(client)["sites"] == []
    for _ in range(2):
        ErrorLog.objects.create(user=user, code="GEN", day=DAY, session_id=daily)
    v = overview(client)
    assert [(x["code"], x["count"]) for x in v["sites"]] == [("GEN", 2)] and v["sites_done"] == []


def test_repairs_from_before_the_update_count_too(client, user):
    errors(user, "GEN", 3)
    LearnSession.objects.create(
        user=user, day=DAY, kind="repair", lesson_id="GEN", finished_at=clock.day_offset(0),
        stats={"right": 9, "total": 10, "errors": {"GEN": 1}},
    )  # fmt: skip
    assert overview(client)["sites"] == []
    errors(user, "GEN", 2, days_ago=0)
    assert overview(client)["sites"][0]["count"] == 2


def test_a_weak_repair_leaves_the_site_open(client, user):
    errors(user, "GEN", 3)
    assert repair(client, user, "GEN", wrong=5)["repair"]["done"] is False
    v = overview(client)
    assert [x["code"] for x in v["sites"]] == ["GEN"] and v["sites_done"] == []


@pytest.mark.parametrize("code, words", [("LEX", ["mesa", "casa", "libro"]), ("ORT", ["jardin", "arbol", "avion"])])
def test_word_sites_are_repaired_with_own_words(client, user, code, words):
    """Regression: Für Wortschatz und Akzente fehlten am Anfang die Aufgaben, „Reparieren“ sprang nur auf „Heute“."""
    LessonState.objects.exclude(lesson_id="L01").delete()
    accented = [w["id"] for w in catalog.words().values() if set("áéíóú") & set(w["es"]) and " " in w["es"]][:4]
    for wid in accented if code == "ORT" else words:
        reviews.add_new(user, "word", wid, reviews.PRODUCE, clock.day_offset(0))
    errors(user, code, 2)
    assert overview(client)["sites"][0]["repairable"] is True
    assert repair(client, user, code)["repair"]["done"] is True
    assert overview(client)["sites"] == []


def test_site_without_material_says_so(client, user):
    errors(user, "PP", 2)
    assert overview(client)["sites"][0]["repairable"] is False


def test_repair_without_material_is_409(client, user):
    assert post(client, "/api/learning/sessions", {"kind": "repair", "code": "PP"}).status_code == 409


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


# ---------- Spickzettel ----------


def rule_cards(user, lid):
    return ReviewState.objects.filter(user=user, item_kind="rule", item_id__startswith=f"{lid}:")


def play(client, kind, lid):
    s = post(client, "/api/learning/sessions", {"kind": kind, "lesson": lid}).json()
    i = s["pos"]
    while not (r := solve(client, s["id"], i).json())["finished"]:
        i = r["next"]
    return s, r["result"]


def sheet(client, lid):
    return next(c for c in overview(client)["cheat"] if c["id"] == lid)


def test_cheat_sheet_grows_like_a_word(client, user):
    """Ein Spickzettel ist so groß wie seine schwächste Karte; ohne Karten ist er noch nicht gepflanzt."""
    assert sheet(client, "L01")["interval"] is None and sheet(client, "L01")["due"] is False
    for k, iv in enumerate((30, 10, 4)):
        ReviewState.objects.create(
            user=user, item_kind="rule", item_id=f"L01:{k}", skill="rule", interval=iv, due=clock.day_offset(k)
        )
    assert sheet(client, "L01")["interval"] == 4 and sheet(client, "L01")["due"] is True
    assert sheet(client, "L02")["interval"] is None


def test_practice_a_cheat_sheet(client, user):
    """Üben pflanzt fehlende Karten und lässt sie wachsen, auch bei erkannten Lektionen."""
    s, result = play(client, "rule", "L03")
    assert s["kind"] == "rule" and s["lesson"]["id"] == "L03" and 5 <= len(s["tasks"]) <= 12
    cards = rule_cards(user, "L03")
    assert cards.count() == len(catalog.lesson("L03")["srs"]) and set(cards.values_list("reps", flat=True)) == {1}
    assert sheet(client, "L03")["interval"] == 1 and sheet(client, "L03")["due"] is False
    assert LessonState.objects.get(user=user, lesson_id="L03").status == "skipped"  # nur geübt, nicht neu gelernt
    assert post(client, "/api/learning/sessions").status_code == 200  # Tagessitzung bleibt möglich


def test_learn_a_done_lesson_again(client, user):
    ReviewState.objects.create(
        user=user, item_kind="rule", item_id="L01:0", skill="rule", interval=30, reps=5, due=clock.day_offset(20)
    )
    before = LessonState.objects.get(user=user, lesson_id="L01").day
    s, result = play(client, "relearn", "L01")
    assert {t["ch"] for t in s["tasks"]} >= {"neu", "practice", "apply"} and "theory" in {t["type"] for t in s["tasks"]}
    old = ReviewState.objects.get(user=user, item_id="L01:0")
    assert old.interval == 30 and clock.local_date(old.due) == DAY + timedelta(days=1)  # bleibt groß, morgen geprüft
    assert rule_cards(user, "L01").count() == len(catalog.lesson("L01")["srs"])
    assert LessonState.objects.get(user=user, lesson_id="L01").day == before  # zählt nicht als Neustoff
    assert result["can"] is None


@pytest.mark.parametrize("planned, want", [("L02", "L02"), ("", "L01")])
def test_weak_relearning_does_not_push_out_a_planned_lesson(client, user, planned, want):
    """Regression (Review): L02 war zum Festigen vorgemerkt und wurde stillschweigend durch L01 ersetzt."""
    LearnerProfile.objects.filter(user=user).update(consolidate=planned)
    s = post(client, "/api/learning/sessions", {"kind": "relearn", "lesson": "L01"}).json()
    row = LearnSession.objects.get(id=s["id"])
    row.pos = len(row.tasks) - 1
    row.stats = {**row.stats, "p_right": 1, "p_total": 10}
    row.save()
    result = solve(client, row.id, row.pos).json()["result"]
    assert LearnerProfile.objects.get(user=user).consolidate == want
    assert result["consolidate"] is (want == "L01")  # nur ankündigen, was wirklich kommt


def test_learning_again_keeps_known_words_known(client, user):
    """Regression (Review): Nochmal gelernt galt eine eingestufte Lektion als „gelernt“, und alle ihre Wörter ohne
    Karte fehlten plötzlich in den Szenarien."""
    missing = lambda: {s["id"]: s["words"]["miss"] for s in scenarios.list_for(user)}  # noqa: E731
    before = missing()
    play(client, "relearn", "L03")
    after = missing()
    assert all(after[k] <= before[k] for k in before)
    assert LessonState.objects.get(user=user, lesson_id="L03").status == "skipped"


@pytest.mark.parametrize("kind", ["rule", "relearn"])
def test_only_done_lessons_can_be_repeated(client, user, kind):
    assert post(client, "/api/learning/sessions", {"kind": kind, "lesson": "L99"}).status_code == 404
    assert post(client, "/api/learning/sessions", {"kind": kind, "lesson": "L05"}).status_code == 409
    a = post(client, "/api/learning/sessions", {"kind": kind, "lesson": "L01"}).json()
    assert post(client, "/api/learning/sessions", {"kind": kind, "lesson": "L01"}).json()["id"] == a["id"]
