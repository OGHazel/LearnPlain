"""Tagessitzung: Aufbau, Fortsetzen, Antworten auf dem Server, Wiederholen falscher Aufgaben, 70-%-Regel."""

from datetime import date, timedelta

import pytest
from django.contrib.auth import get_user_model
from django.test import Client

from apps.content.services import catalog
from apps.learning.models import ErrorLog, LearnerProfile, LearnSession, ReviewState
from apps.learning.services import clock

from .conftest import post

MONDAY = date(2026, 3, 2)
ORDER = ["warm", "neu", "practice", "apply", "check"]


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: MONDAY)


@pytest.fixture
def placed(client):
    user = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=user, placed_on=MONDAY)
    return user


def start(client):
    r = post(client, "/api/learning/sessions")
    assert r.status_code == 200, r.content
    return r.json()


def answer(client, sid, index, value):
    return post(client, f"/api/learning/sessions/{sid}/answers", {"index": index, "answer": value})


def server_task(sid, index):
    """Aufgabe mit Lösung, so wie sie auf dem Server liegt."""
    return LearnSession.objects.get(id=sid).tasks[index]


def skip_to(client, s, kind):
    """Beantwortet alles bis zur ersten Aufgabe vom Typ kind richtig und gibt deren Index zurück."""
    i = s["pos"]
    while s["tasks"][i]["type"] != kind:
        solve(client, s["id"], i)
        s = client.get(f"/api/learning/sessions/{s['id']}").json()
        i = s["pos"]
    return i, s


def solve(client, sid, i):
    t = server_task(sid, i)
    it = t["item"]
    if t["type"] in ("theory", "vintro"):
        return answer(client, sid, i, {})
    if t["type"] == "notice":
        return answer(client, sid, i, {"o": it["q"]["a"]})
    if t["type"] in ("choice", "vmc"):
        r = answer(client, sid, i, {"o": it["a"]})
        if it.get("r"):
            r = answer(client, sid, i, {"r": it["ra"]})
        return r
    if t["type"] in ("type", "review", "vtype", "vsyn"):
        return answer(client, sid, i, {"text": it["a"][0]})
    if t["type"] == "vflip":
        return answer(client, sid, i, {"knew": True})
    if t["type"] == "order":
        from apps.learning.services.tasks import tiles_of

        answer(client, sid, i, {"tiles": tiles_of(it["w"])})
        return answer(client, sid, i, {"text": " ".join(it["w"])})
    if t["type"] == "read":
        for k, q in enumerate(it["q"]):
            r = answer(client, sid, i, {"q": k, "o": q["a"]})
        return r
    if t["type"] == "write":
        answer(client, sid, i, {"text": it["model"]})
        return answer(client, sid, i, {"self": []})
    if t["type"] in ("parrot", "vsay"):  # Browser-Spracherkennung als Weg ohne Aussprache-Dienst
        return answer(client, sid, i, {"transcript": it["es"]})
    if t["type"] == "pair":
        return answer(client, sid, i, {"transcript": it[it["target"]]["es"]})
    if t["type"] == "dict":
        return answer(client, sid, i, {"text": it["es"]})
    raise AssertionError(t["type"])


# ---------- Aufbau ----------


def test_lesson_session_structure(client, placed):
    s = start(client)
    chs = [t["ch"] for t in s["tasks"]]
    assert chs == sorted(chs, key=ORDER.index) and set(chs) == {"neu", "practice", "apply"}
    types = [t["type"] for t in s["tasks"]]
    assert types.index("theory") < types.index("choice") and types[-1] == "write" and "read" in types
    intro = [t for t in s["tasks"] if t["type"] == "vintro"]
    assert len(intro) == 1 and 0 < len(intro[0]["item"]["words"]) <= 8
    assert s["lesson"]["id"] == "L01" and s["pos"] == 0


def test_tasks_reach_client_without_solutions(client, placed):
    s = start(client)
    for t in s["tasks"]:
        it = t["item"]
        assert not {"a", "ra", "why", "rule", "accent", "model"} & set(it), (t["type"], it)
        for q in it.get("q", []) if isinstance(it.get("q"), list) else []:
            assert "a" not in q


def test_second_start_same_day_resumes(client, placed):
    s1 = start(client)
    answer(client, s1["id"], 0, {})
    s2 = start(client)
    assert s2["id"] == s1["id"] and s2["pos"] == 1


def test_start_needs_placement(client):
    assert post(client, "/api/learning/sessions").status_code == 409


def test_warmup_with_due_rule_cards(client, placed):
    ReviewState.objects.create(user=placed, item_kind="rule", item_id="L01:0", skill="rule", due=clock.start_of(MONDAY))
    s = start(client)
    assert s["tasks"][0]["ch"] == "warm" and s["tasks"][0]["type"] == "review"
    assert s["tasks"][0]["item"]["p"] == catalog.lesson("L01")["srs"][0]["p"]


# ---------- Antworten ----------


def test_choice_wrong_logs_code_and_stays(client, placed):
    s = start(client)
    i, s = skip_to(client, s, "choice")
    it = server_task(s["id"], i)["item"]
    r = answer(client, s["id"], i, {"o": 1 - it["a"]}).json()
    assert r["ok"] is False and r["done"] is False
    assert ErrorLog.objects.filter(user=placed, code=it["code"]).count() == 1
    r = answer(client, s["id"], i, {"o": it["a"]}).json()
    assert r["ok"] is True and r["done"] is True and r["next"] == i + 1
    assert ErrorLog.objects.filter(user=placed).count() == 1  # zweiter Versuch loggt nicht nochmal


def test_type_hint_ladder(client, placed):
    s = start(client)
    i, s = skip_to(client, s, "type")
    it = server_task(s["id"], i)["item"]
    r1 = answer(client, s["id"], i, {"text": "xxx"}).json()
    r2 = answer(client, s["id"], i, {"text": "xxx"}).json()
    r3 = answer(client, s["id"], i, {"text": "xxx"}).json()
    assert (r1["done"], r2["done"], r3["done"]) == (False, False, True)
    assert r1["feedback"]["hint"] and r2["feedback"]["rule"] == it["rule"] and r3["feedback"]["exact"] == it["a"][0]


def test_accent_only_counts_as_correct_with_hint(client, placed):
    s = start(client)
    i, s = skip_to(client, s, "type")
    it = server_task(s["id"], i)["item"]
    exact = it.get("accent") or it["a"][0]
    import unicodedata

    no_acc = "".join(c for c in unicodedata.normalize("NFD", exact) if unicodedata.category(c) != "Mn")
    r = answer(client, s["id"], i, {"text": no_acc}).json()
    assert r["ok"] is True and r["done"] is True


def test_wrong_review_card_comes_again_at_chapter_end(client, placed):
    ReviewState.objects.create(user=placed, item_kind="rule", item_id="L01:0", skill="rule", due=clock.start_of(MONDAY))
    s = start(client)
    n = len(s["tasks"])
    r = answer(client, s["id"], 0, {"text": "falsch"}).json()
    assert r["ok"] is False and r["done"] is True and r["inserted"] == 1
    tasks = LearnSession.objects.get(id=s["id"]).tasks
    warm = [k for k, t in enumerate(tasks) if t["ch"] == "warm"]
    assert len(tasks) == n + 1 and tasks[warm[-1]]["type"] == "review" and tasks[warm[-1]].get("again")
    st = ReviewState.objects.get(user=placed, item_kind="rule", item_id="L01:0")
    assert st.lapses == 1


def test_low_practice_score_adds_easier_tasks(client, placed):
    s = start(client)
    sid = s["id"]
    first_apply = next(k for k, t in enumerate(s["tasks"]) if t["ch"] == "apply")
    i = s["pos"]
    while i < first_apply:
        t = server_task(sid, i)
        if t["ch"] == "practice" and t["type"] in ("type", "vtype"):
            while not answer(client, sid, i, {"text": "xxx"}).json()["done"]:
                pass
        elif t["ch"] == "practice" and t["type"] == "choice":
            answer(client, sid, i, {"o": 1 - t["item"]["a"] if t["item"]["a"] < 2 else 0})
            solve(client, sid, i)
        else:
            solve(client, sid, i)
        i = client.get(f"/api/learning/sessions/{sid}").json()["pos"]
        first_apply = next(k for k, t in enumerate(LearnSession.objects.get(id=sid).tasks) if t["ch"] == "apply")
    tasks = LearnSession.objects.get(id=sid).tasks
    extra = [t for t in tasks if t.get("info")]
    assert len(extra) == 3 and all(t["ch"] == "practice" and t["type"] == "choice" for t in extra)


# ---------- Zugriff und Reihenfolge ----------


def test_foreign_session_is_404(client, placed):
    s = start(client)
    other = get_user_model().objects.create_user("eva", password="geheim-geheim")
    c = Client()
    c.force_login(other)
    c.get("/api/auth/csrf")
    assert c.get(f"/api/learning/sessions/{s['id']}").status_code == 404
    r = c.post(
        f"/api/learning/sessions/{s['id']}/answers",
        '{"index": 0, "answer": {}}',
        content_type="application/json",
        HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value,
    )
    assert r.status_code == 404


def test_wrong_index_is_409(client, placed):
    s = start(client)
    assert answer(client, s["id"], 3, {}).status_code == 409


def test_malformed_answer_is_422(client, placed):
    s = start(client)
    i, s = skip_to(client, s, "choice")
    assert answer(client, s["id"], i, {"o": "abc"}).status_code == 422
    assert answer(client, s["id"], i, {"o": 99}).status_code == 422


def test_order_tiles_do_not_give_away_the_solution(db):
    from apps.learning.services import tasks

    task = {
        "ch": "practice",
        "type": "order",
        "item": {"w": ["Mi", "hermano", "habla", "tres", "idiomas."], "de": "x", "code": "ORD"},
    }
    tiles = tasks.public(task)["item"]["tiles"]
    assert sorted(tiles) == sorted(["mi", "hermano", "habla", "tres", "idiomas"])
    r = tasks.handle(task, {"tiles": ["mi", "hermano", "habla", "tres", "idiomas"]})
    assert r["ok"] is True and r["done"] is False
    r = tasks.handle(task, {"text": "Mi hermano habla tres idiomas."})
    assert r["ok"] is True and r["done"] is True


def test_order_tiles_keep_names_capitalized(db):
    from apps.learning.services import tasks

    task = {"ch": "practice", "type": "order", "item": {"w": ["¿Ana", "vive", "aquí?"], "de": "x", "code": "ORD"}}
    assert sorted(tasks.public(task)["item"]["tiles"]) == sorted(["Ana", "vive", "aquí"])


def test_no_typing_help_in_check_mode(db):
    from apps.learning.services import tasks

    task = {
        "ch": "check",
        "type": "type",
        "test": True,
        "item": {"s": "___ libro", "a": ["el"], "code": "GEN", "rule": "r"},
    }
    assert "help" not in tasks.public(task)["item"]
    assert tasks.public({**task, "test": False})["item"]["help"] == {"first": "e", "len": 2}


# ---------- Regressionen aus dem Review von PR #9 ----------


def test_session_continues_after_midnight(client, placed, monkeypatch):
    state = {"d": MONDAY}
    monkeypatch.setattr(clock, "today", lambda: state["d"])
    s1 = start(client)
    for i in range(3):
        solve(client, s1["id"], i)
    state["d"] = MONDAY + timedelta(days=1)
    s2 = start(client)
    assert s2["id"] == s1["id"] and s2["pos"] == 3
    assert LearnSession.objects.filter(user=placed).count() == 1


@pytest.mark.parametrize(
    "task,value",
    [
        (
            {"ch": "practice", "type": "order", "item": {"w": ["la", "casa"], "de": "", "code": "ORD"}},
            {"tiles": [1, "a"]},
        ),
        (
            {"ch": "practice", "type": "order", "item": {"w": ["la", "casa"], "de": "", "code": "ORD"}},
            {"tiles": "la casa"},
        ),
        (
            {
                "ch": "apply",
                "type": "write",
                "item": {"minSent": 1, "req": [], "model": "Hola.", "codes": ["GEN"]},
                "st": {"tries": 0, "first": True, "phase": "self", "passed": True},
            },
            {"self": [{"x": 1}]},
        ),
    ],
)
def test_wrong_answer_types_are_rejected(db, task, value):
    from apps.learning.services import tasks

    with pytest.raises(tasks.BadAnswer):
        tasks.handle(task, value)


def test_reason_phase_survives_reload(client, placed):
    """Regression: Neuladen während „Und warum?“ ließ die Aufgabe in der Ausgangsfrage hängen (Server wartete
    auf die Begründung, der Client schickte die Option -> 422 ohne Ausweg)."""
    s = start(client)
    tasks = LearnSession.objects.get(id=s["id"]).tasks
    i = next((k for k, t in enumerate(tasks) if t["type"] == "choice" and t["item"].get("r")), None)
    assert i is not None, "Lektion ohne Begründungsfrage"
    for k in range(i):
        solve(client, s["id"], k)
    assert client.get(f"/api/learning/sessions/{s['id']}").json()["tasks"][i]["item"].get("phase") is None
    answer(client, s["id"], i, {"o": tasks[i]["item"]["a"]})
    pub = client.get(f"/api/learning/sessions/{s['id']}").json()["tasks"][i]["item"]
    assert pub["phase"] == "r" and pub["r"]


def test_answer_of_only_punctuation_is_422_not_500(client, placed):
    """Regression (gefunden von mypy): „¿?“ ist nicht leer, wird normalisiert aber zu nichts -> vorher 500."""
    s = start(client)
    i, s = skip_to(client, s, "type")
    r = answer(client, s["id"], i, {"text": "¿?"})
    assert r.status_code == 422
    assert LearnSession.objects.get(id=s["id"]).pos == i  # kein Versuch verbraucht


# ---------- Aufgabe 17: Antworten mischen ----------


def test_right_answer_is_not_always_first(client, monkeypatch):
    """In den Quelldaten steht die Lösung fast immer an erster Stelle; angezeigt wird gemischt."""
    from apps.learning.services import session_builder

    at = []
    for L in catalog.lessons():
        for x in L.get("choice", []) + L.get("mixed", []):
            it = session_builder._t("practice", "choice", x)["item"]
            assert sorted(it["o"]) == sorted(x["o"]) and it["o"][it["a"]] == x["o"][x["a"]]
            if x.get("r"):
                assert it["r"][it["ra"]] == x["r"][x["ra"]]
            at.append(it["a"] == 0)
        for q, src in zip(session_builder._t("apply", "read", L["read"])["item"]["q"], L["read"]["q"], strict=True):
            assert q["o"][q["a"]] == src["o"][src["a"]]
            at.append(q["a"] == 0)
        n = session_builder._t("neu", "notice", L["notice"])["item"]["q"]
        assert n["o"][n["a"]] == L["notice"]["q"]["o"][L["notice"]["q"]["a"]]
    assert 0.3 < sum(at) / len(at) < 0.55


def test_mixing_leaves_the_catalog_alone_and_changes_from_day_to_day(client, monkeypatch):
    from datetime import date

    from apps.learning.services import clock, session_builder

    src = [x for L in catalog.lessons() for x in L.get("choice", [])]
    before = [list(x["o"]) for x in src]
    seen = set()
    for d in range(1, 9):
        monkeypatch.setattr(clock, "today", lambda d=d: date(2026, 3, d))
        seen.add(tuple(session_builder._t("practice", "choice", src[0])["item"]["o"]))
    assert len(seen) > 1 and [x["o"] for x in src] == before
