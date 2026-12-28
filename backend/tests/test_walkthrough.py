"""Durchlauf über alle Inhalte (Aufgabe 9): Jede Lektion und jede Einheit jedes Szenarios lässt sich als
Sitzung bauen und mit den richtigen Antworten zu Ende spielen. Damit fällt neuer Inhalt, der die
Sitzungslogik bricht (unbekannter Aufgabentyp, unlösbare Aufgabe, Serverfehler), schon in der CI auf.
Läuft als eigener Job (`pytest -m walkthrough`), weil er die Laufzeit der übrigen Tests verdoppeln würde."""

import json
from datetime import date
from pathlib import Path

import pytest
from django.contrib.auth import get_user_model

from apps.content.services import catalog
from apps.learning.models import LearnerProfile, LearnSession, ScenarioState
from apps.learning.services import clock

from .conftest import post
from .test_scenarios import finish_all
from .test_session import solve

pytestmark = pytest.mark.walkthrough
DAY = date(2026, 3, 2)


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch):
    monkeypatch.setattr(clock, "today", lambda: DAY)


@pytest.fixture
def user(client):
    u = get_user_model().objects.get(username="max")
    LearnerProfile.objects.create(user=u, placed_on=DAY)
    return u


def play(client, s):
    """Sitzung mit den richtigen Antworten zu Ende spielen; jede Antwort muss angenommen werden."""
    i, r = s["pos"], None
    for _ in range(len(s["tasks"]) * 3):
        resp = solve(client, s["id"], i)
        assert resp.status_code == 200, (s["tasks"][i]["type"], resp.content)
        r = resp.json()
        if r["finished"]:
            return r["result"]
        i = r["next"]
    raise AssertionError("Sitzung endet nicht")


CONTENT = Path(__file__).resolve().parents[2] / "packages" / "spanisch"


def _ids(name, key):
    """IDs aus den erzeugten Inhaltsdateien (beim Sammeln der Tests gibt es noch keine Datenbank)."""
    return [x["id"] for p in sorted(CONTENT.glob(f"*/{name}.json")) for x in json.loads(p.read_text("utf-8"))[key]]


def lesson_ids():
    return _ids("lessons", "lessons")


def scenario_ids():
    return _ids("scenarios", "scenarios")


def test_parameters_match_the_imported_content(db):
    assert sorted(lesson_ids()) == sorted(L["id"] for L in catalog.lessons())
    assert sorted(scenario_ids()) == sorted(sc["id"] for sc in catalog.scenarios()) and len(scenario_ids()) == 62


@pytest.mark.parametrize("lesson_id", lesson_ids())
def test_every_lesson_can_be_played_through(client, user, lesson_id):
    r = post(client, "/api/learning/sessions", {"kind": "pick", "lesson": lesson_id})
    assert r.status_code == 200, r.content
    s = r.json()
    assert s["tasks"] and LearnSession.objects.get(id=s["id"]).lesson_id == lesson_id
    assert play(client, s) is not None


@pytest.mark.parametrize("scenario_id", scenario_ids())
def test_every_scenario_can_be_played_through(client, user, scenario_id):
    n = len(catalog.scenario(scenario_id)["units"])
    for k in range(n):
        r = post(client, "/api/learning/sessions", {"kind": "scenario", "scenario": scenario_id})
        assert r.status_code == 200, r.content
        s = r.json()
        assert s["scenario"]["unit"] == k
        res = finish_all(client, s)
        assert res["scenario"]["done"] is (k == n - 1)
    assert ScenarioState.objects.get(user=user, scenario_id=scenario_id).done_on == DAY
