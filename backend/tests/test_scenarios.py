"""Szenarien: alle 62 importiert und frei startbar. Jede Einheit ist eine Sitzung (Wörter, Sprachmittel,
Rollenspiel, Generalprobe, mit Lesetext zuletzt Lesen). Das Rollenspiel bewertet der Server: Erkennungsmuster auf die normalisierte
Antwort, im Rollenspiel zwei Versuche mit Tipp, in der Generalprobe einer ohne Hilfen."""

from datetime import date

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import ErrorLog, LearnerProfile, LearnSession, ReviewState, ScenarioState
from apps.learning.services import clock, tasks, vocab

from .conftest import post
from .test_session import answer, solve

DAY = date(2026, 3, 2)
CAFE = "A1-K1-S2"


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


@pytest.fixture
def user(client):
    u = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=u, placed_on=DAY)
    return u


def start(client, kind="scenario", sid=CAFE):
    r = post(client, "/api/learning/sessions", {"kind": kind, "scenario": sid})
    assert r.status_code == 200, r.content
    return r.json()


def at_unit(user, k):
    ScenarioState.objects.update_or_create(user=user, scenario_id=CAFE, defaults={"unit": k})


def role_index(s):
    return next(i for i, t in enumerate(s["tasks"]) if t["type"] == "role")


def you_steps(sid, i):
    steps = LearnSession.objects.get(id=sid).tasks[i]["item"]["steps"]
    return [k for k, st in enumerate(steps) if "you" in st], steps


def correct_text(st):
    return st["model"] if st["you"] == "type" else next(o["t"] for o in st["o"] if o.get("ok"))


def right(st, test=False):
    """Richtige Antwort im Format des Schritts: Auswahl als Index, sonst Text (Generalprobe: immer Text)."""
    if st["you"] == "choice" and not test:
        return {"o": next(n for n, o in enumerate(st["o"]) if o.get("ok"))}
    return {"text": correct_text(st)}


def finish_all(client, s):
    i = s["pos"]
    r = None
    while True:
        t = LearnSession.objects.get(id=s["id"]).tasks[i]
        if t["type"] == "role":
            ks, steps = you_steps(s["id"], i)
            test = bool(LearnSession.objects.get(id=s["id"]).tasks[i].get("test"))
            for k in ks:
                r = answer(client, s["id"], i, {"step": k, **right(steps[k], test)}).json()
        else:
            r = solve(client, s["id"], i).json()
        if r["finished"]:
            return r["result"]
        i = r["next"]


# ---------- Import und Liste ----------


def test_all_62_scenarios_imported(db):
    scs = catalog.scenarios()
    assert len(scs) == 62 and len({s["id"] for s in scs}) == 62
    cafe = catalog.scenario(CAFE)
    # Aufgabe 9: Szenarien mit Lesetext bekommen „Lesen“ als fünfte Einheit (hinten, damit
    # vorhandene Spielstände ihre Stelle behalten); das Café hat einen Lesetext
    assert cafe["title"] == "Im Café bestellen" and [u["kind"] for u in cafe["units"]] == [
        "words",
        "practice",
        "role",
        "role",
        "read",
    ]
    assert cafe["units"][3]["test"] is True


def test_list_shows_progress_and_word_readiness(client, user):
    lst = client.get("/api/learning/scenarios").json()
    assert len(lst) == 62 and [x["level"] for x in lst] == sorted(
        [x["level"] for x in lst], key=["A1", "A2", "B1", "B2", "C1"].index
    )
    cafe = next(x for x in lst if x["id"] == CAFE)
    unit = catalog.scenario(CAFE)["units"][0]  # Aufgabe 14: gezählt wird alles, was vorkommt, nicht nur die Liste
    key, n = len(unit["words"]), len(unit["words"]) + len(unit["more"])
    assert (
        cafe["unit"] == 0
        and cafe["done"] is False
        and cafe["units"] == ["Wörter", "Sprachmittel", "Rollenspiel", "Generalprobe – ohne Hilfen", "Lesen"]
    )
    assert cafe["words"] == {"ok": 0, "prac": 0, "miss": n, "total": n, "key_miss": key}
    vocab.add_words(user, catalog.scenario(CAFE)["units"][0]["words"][:3])
    cafe = client.get(f"/api/learning/scenarios/{CAFE}").json()
    assert cafe["words"]["prac"] == 3 and cafe["words"]["miss"] == n - 3 and len(cafe["missing"]) == key - 3
    assert cafe["words"]["key_miss"] == key - 3 and len(cafe["missing_more"]) == n - key
    assert all(m["es"] for m in cafe["missing"])


def test_unknown_scenario_404(client, user):
    assert client.get("/api/learning/scenarios/X1-K9-S9").status_code == 404
    assert post(client, "/api/learning/sessions", {"kind": "scenario", "scenario": "X1-K9-S9"}).status_code == 404


# ---------- Sitzungen ----------


def test_words_unit_introduces_the_scenario_words(client, user):
    s = start(client)
    assert s["kind"] == "scenario" and s["scenario"] == {
        "id": CAFE,
        "unit": 0,
        "units": 5,  # mit Lesen (Aufgabe 9)
        "title": "Im Café bestellen",
    }
    intro = [t for t in s["tasks"] if t["type"] == "vintro"]
    assert intro and {w["id"] for w in intro[0]["item"]["words"]} <= set(catalog.scenario(CAFE)["units"][0]["words"])


def test_scenario_does_not_block_the_daily_session(client, user):
    start(client)
    daily = post(client, "/api/learning/sessions").json()
    assert daily["kind"] == "lesson"
    # und das offene Szenario wird wieder aufgenommen, nicht neu gebaut
    s2 = start(client)
    assert s2["kind"] == "scenario"


def test_all_units_complete_the_scenario(client, user):
    # Aufgabe 9: fünf Einheiten statt vier (Lesen am Ende), fertig erst nach der letzten
    for k in range(5):
        s = start(client)
        assert s["scenario"]["unit"] == k
        res = finish_all(client, s)
        assert res["scenario"]["done"] is (k == 4)
    assert res["can"] == catalog.scenario(CAFE)["can"]
    st = ScenarioState.objects.get(user=user, scenario_id=CAFE)
    assert st.done_on == DAY
    # durchgespielt: neu starten beginnt wieder bei Einheit 0
    assert start(client)["scenario"]["unit"] == 0


def test_scenario_session_counts_as_learning_day(client, user):
    finish_all(client, start(client))
    assert client.get("/api/learning/today").json()["week"]["count"] == 1


# ---------- Rollenspiel ----------


def test_role_reaches_client_without_solutions(client, user):
    at_unit(user, 2)
    s = start(client)
    i = role_index(s)
    pub = s["tasks"][i]["item"]
    assert pub["partner"]
    for st in pub["steps"]:
        assert not ({"acc", "model", "ok", "fb", "code"} & set(st))
        if "o" in st:
            assert all(isinstance(o, str) for o in st["o"])


def test_role_type_step_with_pattern(client, user):
    at_unit(user, 2)
    s = start(client)
    i = role_index(s)
    ks, steps = you_steps(s["id"], i)
    k = next(k for k in ks if steps[k]["you"] == "type" and "tostada" in steps[k]["acc"][0])
    for before in [x for x in ks if x < k]:
        answer(client, s["id"], i, {"step": before, **right(steps[before])})
    r = answer(client, s["id"], i, {"step": k, "text": "Y una TOSTADA, por favor"}).json()
    assert r["ok"] is True and r["feedback"]["step_done"] is True


def test_role_two_tries_then_model(client, user):
    at_unit(user, 2)
    s = start(client)
    i = role_index(s)
    ks, steps = you_steps(s["id"], i)
    k = next(k for k in ks if steps[k]["you"] == "type")
    for before in [x for x in ks if x < k]:
        answer(client, s["id"], i, {"step": before, **right(steps[before])})
    r1 = answer(client, s["id"], i, {"step": k, "text": "no sé"}).json()
    assert r1["ok"] is False and r1["feedback"]["step_done"] is False and r1["feedback"]["hint"] == steps[k]["hint"]
    r2 = answer(client, s["id"], i, {"step": k, "text": "tampoco"}).json()
    assert r2["feedback"]["step_done"] is True and r2["feedback"]["model"] == steps[k]["model"]
    assert ErrorLog.objects.filter(user=user, code="LEX").count() == 1


def test_role_choice_wrong_gives_feedback_and_code(client, user):
    at_unit(user, 2)
    s = start(client)
    i = role_index(s)
    ks, steps = you_steps(s["id"], i)
    k = next(k for k in ks if steps[k]["you"] == "choice")
    for before in [x for x in ks if x < k]:
        answer(client, s["id"], i, {"step": before, **right(steps[before])})
    bad = next(n for n, o in enumerate(steps[k]["o"]) if not o.get("ok"))
    r = answer(client, s["id"], i, {"step": k, "o": bad}).json()
    assert r["ok"] is False and r["feedback"]["fb"] == steps[k]["o"][bad]["fb"] and not r["feedback"]["step_done"]
    assert ErrorLog.objects.filter(user=user, code=steps[k]["o"][bad]["code"]).exists()


def test_rehearsal_has_no_help_and_one_try(client, user):
    at_unit(user, 3)
    s = start(client)
    i = role_index(s)
    pub = s["tasks"][i]
    assert pub["test"] is True
    assert all("hint" not in st and "o" not in st for st in pub["item"]["steps"])
    ks, steps = you_steps(s["id"], i)
    r = answer(client, s["id"], i, {"step": ks[0], "text": "nada"}).json()
    assert r["feedback"]["step_done"] is True and r["feedback"]["model"]


def test_role_wrong_step_order_rejected(client, user):
    at_unit(user, 2)
    s = start(client)
    i = role_index(s)
    ks, _ = you_steps(s["id"], i)
    assert answer(client, s["id"], i, {"step": ks[1], "text": "hola"}).status_code == 422


# ---------- Vorbereitung ----------


def test_prep_session_practices_missing_words(client, user):
    s = start(client, kind="prep")
    assert s["kind"] == "prep"
    ids = set(catalog.scenario(CAFE)["units"][0]["words"])
    assert {w["id"] for t in s["tasks"] if t["type"] == "vintro" for w in t["item"]["words"]} <= ids
    finish_all(client, s)
    assert ReviewState.objects.filter(user=user, item_kind="word", item_id__in=ids).exists()
    assert not ScenarioState.objects.filter(user=user, scenario_id=CAFE, unit__gt=0).exists()


def test_bad_kind_422(client, user):
    assert post(client, "/api/learning/sessions", {"kind": "alles"}).status_code == 422


def test_today_offers_the_current_scenario(client, user):
    assert client.get("/api/learning/today").json()["scenario"] is None
    finish_all(client, start(client))
    sc = client.get("/api/learning/today").json()["scenario"]
    assert sc == {
        "id": CAFE,
        "title": "Im Café bestellen",
        "emoji": catalog.scenario(CAFE)["emoji"],
        "unit": 1,
        "units": 5,  # mit Lesen (Aufgabe 9)
        "next": "Sprachmittel",
    }


def test_role_progress_survives_reload(client, user):
    at_unit(user, 2)
    s = start(client)
    i = role_index(s)
    ks, steps = you_steps(s["id"], i)
    assert s["tasks"][i]["item"]["at"] == ks[0]
    answer(client, s["id"], i, {"step": ks[0], **right(steps[ks[0]])})
    again = client.get(f"/api/learning/sessions/{s['id']}").json()["tasks"][i]["item"]
    assert again["at"] == ks[1]


# ---------- Lesen (Aufgabe 9) ----------

# Szenario ohne Lesetext: seit Aufgabe 10 hat jedes einen; geprüft im Builder (test_lessons_content.py)


def test_reading_unit_hides_solutions_and_is_graded_on_server(client, user):
    at_unit(user, 4)
    s = start(client)
    k, t = next((k, t) for k, t in enumerate(s["tasks"]) if t["type"] == "read")
    assert t["item"]["text"] and t["item"]["title"] and "gloss" in t["item"]  # Glossar darf leer sein
    assert all(set(q) == {"q", "o"} for q in t["item"]["q"])  # keine Lösung im Client
    q = LearnSession.objects.get(id=s["id"]).tasks[k]["item"]["q"]
    wrong = answer(client, s["id"], k, {"q": 0, "o": (q[0]["a"] + 1) % len(q[0]["o"])}).json()
    assert wrong["ok"] is False and wrong["feedback"]["answer"] == q[0]["a"]
    assert ErrorLog.objects.filter(user=user, code="LEX").exists()


def test_reading_completes_the_scenario(client, user):
    at_unit(user, 4)
    res = finish_all(client, start(client))
    assert res["scenario"] == {"id": CAFE, "unit": 4, "units": 5, "done": True}
    assert ScenarioState.objects.get(user=user, scenario_id=CAFE).done_on == DAY


def test_progress_from_four_units_survives_the_new_unit(client, user):
    """Spielstände von vor Aufgabe 9 (4 Einheiten): Geschafftes bleibt geschafft, Angefangenes an seiner Stelle."""
    old_day = date(2026, 2, 1)
    ScenarioState.objects.create(user=user, scenario_id=CAFE, unit=4, done_on=old_day)
    ScenarioState.objects.create(user=user, scenario_id="A1-K1-S1", unit=3)
    rows = {x["id"]: x for x in client.get("/api/learning/scenarios").json()}
    assert rows[CAFE]["done"] is True and rows["A1-K1-S1"]["done"] is False
    # das geschaffte Café bietet die neue Einheit an, ohne den Abschluss zu verlieren
    assert start(client)["scenario"]["unit"] == 4
    assert ScenarioState.objects.get(user=user, scenario_id=CAFE).done_on == old_day
    # das angefangene Szenario geht mit der Generalprobe weiter
    assert start(client, sid="A1-K1-S1")["scenario"]["unit"] == 3


@pytest.mark.parametrize(
    ("sid", "model", "said"),
    [
        ("A2-K5-S14", "andén", "¿De qué vía sale?"),
        ("A2-K6-S21", "¡Está muy buena!", "¡Está muy rica!"),
        ("A2-K6-S21", "¡Está muy buena!", "Está deliciosa."),
        ("A2-K7-S20", "¿Qué llevo?", "¿Qué puedo llevar?"),
        ("A2-K7-S26", "Quiero apuntarme al gimnasio.", "Quiero inscribirme."),
        ("A2-K8-S22", "Quiero cortarme el pelo.", "Quiero un corte de pelo."),
        ("B2-K14-S42", "Propongo que repartamos", "Propongo que distribuyamos mejor las tareas."),
        ("B2-K14-S44", "¿Podemos tener una tutoría", "¿Podemos tener una cita la semana que viene?"),
        ("B2-K15-S49", "Lo he reiniciado dos veces", "Lo he reiniciado 2 veces."),
        ("C1-K17-S55", "un acuse de recibo", "Les pido una confirmación de recepción."),
    ],
)
def test_common_alternatives_count_in_role_plays(db, sid, model, said):
    """Aufgabe 17: Gängige Antworten, die das Erkennungsmuster bisher ablehnte."""
    steps = [
        st for u in catalog.need_scenario(sid)["units"] for st in u.get("steps", []) if model in st.get("model", "")
    ]
    assert steps, "Schritt nicht gefunden"
    assert all(tasks._role_hit(st, said) for st in steps)


@pytest.mark.parametrize(
    ("sid", "model", "said", "ok"),
    [
        ("A2-K7-S20", "¿Qué llevo?", "¿Qué llevas?", False),
        ("A2-K7-S20", "¿Qué llevo?", "¿Qué trae?", False),
        ("A2-K7-S20", "¿Qué llevo?", "¿Qué traigo?", True),
        ("A2-K7-S20", "¿Qué llevo?", "¿Tengo que traer algo?", True),
        ("C1-K17-S55", "un acuse de recibo", "Confirmo su cita.", False),
        ("C1-K17-S55", "un acuse de recibo", "Le ruego que confirme la recepción.", True),
    ],
)
def test_role_play_alternatives_are_not_too_generous(db, sid, model, said, ok):
    steps = [
        st for u in catalog.need_scenario(sid)["units"] for st in u.get("steps", []) if model in st.get("model", "")
    ]
    assert steps and all(tasks._role_hit(st, said) is ok for st in steps)
