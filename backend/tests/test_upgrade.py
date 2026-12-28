"""Upgrade-Test: Datenbank auf den Stand eines früheren Releases zurücksetzen, dort gespeicherten Fortschritt
anlegen (mit den Modellen von damals), auf den neuesten Stand migrieren und prüfen, dass nichts verloren
geht oder falsch übernommen wird. Eine frische Testdatenbank würde diesen Fall nie sehen.

Läuft als eigener Job (`pytest -m migrations`), weil er das Schema umbaut: Die anderen Tests laufen in
einer eigenen Sitzung auf dem fertigen Schema. Bei jedem Release, das Migrationen bringt, kommt hier ein
neuer Stand mit Seed und Prüfung dazu; ältere Stände bleiben, damit auch lange nicht aktualisierte
Installationen abgedeckt sind.
"""

from datetime import timedelta

import pytest
from django.db import connection
from django.db.migrations.executor import MigrationExecutor
from django.utils import timezone

pytestmark = [pytest.mark.migrations, pytest.mark.django_db(transaction=True)]


def migrate(targets):
    """Auf die Ziele migrieren und die historischen Modelle dieses Stands zurückgeben."""
    ex = MigrationExecutor(connection)
    ex.loader.build_graph()
    ex.migrate(targets)
    ex = MigrationExecutor(connection)  # Graph nach dem Lauf neu lesen
    return ex.loader.project_state(targets).apps


def latest():
    ex = MigrationExecutor(connection)
    return ex.loader.graph.leaf_nodes()


# ---------- Stand „Grundgerüst“ (vor Aufgabe 2): Wortkarten ohne skill, Spielrunden ohne items ----------

GRUNDGERUEST = [("content", "0001_initial"), ("games", "0001_initial"), ("learning", "0001_initial")]


def seed_grundgeruest(apps):
    User = apps.get_model("auth", "User")
    ReviewState = apps.get_model("learning", "ReviewState")
    GameSession = apps.get_model("games", "GameSession")
    Attempt = apps.get_model("games", "Attempt")
    now = timezone.now()
    u = User.objects.create(username="alt", password="!")
    other = User.objects.create(username="andere", password="!")
    for k, wid in enumerate(["casa", "perro", "agua"]):
        ReviewState.objects.create(
            user=u,
            item_kind="word",
            item_id=wid,
            due=now + timedelta(days=k),
            interval=float(k + 1),
            ease=2.3,
            reps=k + 1,
            lapses=k,
            last_grade=2,
        )
    ReviewState.objects.create(user=other, item_kind="word", item_id="casa", due=now, interval=9.0)
    done = GameSession.objects.create(
        user=u, game="artikel", cluster="A1-K1", tier=1, finished=now, total=2, correct=1, duration_ms=5000
    )
    Attempt.objects.create(session=done, item_id="casa", correct=True)
    Attempt.objects.create(session=done, item_id="perro", correct=False)
    GameSession.objects.create(user=u, game="artikel", cluster="A1-K1", tier=1)  # angefangen, nicht beendet
    return {"user": u.id, "other": other.id, "open": GameSession.objects.get(finished__isnull=True).id}


def verify_grundgeruest(ids):
    from django.contrib.auth import get_user_model

    from apps.games.models import GameSession
    from apps.games.services import sessions as games
    from apps.learning.models import LearnerProfile, ReviewState
    from apps.learning.services import planner, reviews

    u = get_user_model().objects.get(id=ids["user"])
    # Wortkarten vollständig übernommen, alle als „Erkennen“, Lernwerte unverändert
    cards = list(ReviewState.objects.filter(user=u).order_by("item_id"))
    assert [(c.item_id, c.skill, c.interval, c.reps, c.lapses) for c in cards] == [
        ("agua", "recognize", 3.0, 3, 2),
        ("casa", "recognize", 1.0, 1, 0),
        ("perro", "recognize", 2.0, 2, 1),
    ]
    assert ReviewState.objects.get(user_id=ids["other"]).interval == 9.0
    # neue Eindeutigkeit (Wort + Fähigkeit): dasselbe Wort bekommt zusätzlich eine „Sagen“-Karte
    assert reviews.add_new(u, "word", "casa", reviews.PRODUCE, timezone.now()) is True
    # Spielrunden bleiben erhalten; alte Runden ohne items lassen sich noch abschließen
    assert GameSession.objects.filter(user=u, finished__isnull=False).count() == 1
    assert games.rounds_per_cluster(u) == {"A1-K1": 1}
    assert GameSession.objects.get(id=ids["open"]).items == []
    res = games.finish(u, ids["open"], [{"item_id": "agua", "correct": True}], 3000)
    assert res["correct"] == 1 and games.rounds_per_cluster(u) == {"A1-K1": 2}
    # kein Lernprofil aus der Zeit davor: die App beginnt mit der Einstufung, Karten bleiben
    assert not LearnerProfile.objects.filter(user=u).exists()
    assert planner.today(u) == {"needs_placement": True}


# ---------- Stand „Aufgabe 4“: Lernprofile, Lektionen, Tagessitzungen; noch ohne Szenarien und Prüfliste ----------

AUFGABE_4 = [("content", "0002_lessons"), ("games", "0002_session_items"), ("learning", "0003_sessions")]


def seed_aufgabe_4(apps):
    from datetime import date

    User = apps.get_model("auth", "User")
    m = {
        n: apps.get_model("learning", n)
        for n in ("LearnerProfile", "LessonState", "ReviewState", "LearnSession", "DayLog", "ErrorLog")
    }
    u = User.objects.create(username="vier", password="!")
    day = date(2026, 3, 1)
    m["LearnerProfile"].objects.create(user=u, placed_on=day, consolidate="L02")
    m["LessonState"].objects.create(user=u, lesson_id="L01", status="learned", day=day)
    m["LessonState"].objects.create(user=u, lesson_id="L02", status="skipped", day=day)
    m["ReviewState"].objects.create(user=u, item_kind="rule", item_id="L01:0", skill="rule", interval=4.0, reps=2)
    m["ReviewState"].objects.create(user=u, item_kind="word", item_id="casa", skill="produce", interval=8.0)
    m["DayLog"].objects.create(user=u, day=day)
    choice = {"s": "___ problema es grande.", "o": ["El", "La"], "a": 0, "code": "GEN", "why": "el problema"}
    s = m["LearnSession"].objects.create(
        user=u,
        day=day,
        kind="lesson",
        lesson_id="L03",
        pos=1,
        tasks=[
            {"ch": "neu", "type": "theory", "item": {"title": "T", "blocks": []}, "st": {"tries": 0, "first": True}},
            {"ch": "practice", "type": "choice", "item": choice},
        ],
        stats={"right": 0, "total": 0, "p_right": 0, "p_total": 0, "adapted": False, "errors": {"GEN": 2}},
    )
    m["ErrorLog"].objects.create(user=u, code="GEN", day=day, session=s)
    return {"user": u.id, "session": s.id}


def verify_aufgabe_4(ids):
    from django.contrib.auth import get_user_model

    from apps.learning.models import (
        LearnerProfile,
        LearnSession,
        LessonState,
        ReviewState,
        ScenarioState,
        SoundStat,
        SpeedRun,
    )
    from apps.learning.services import planner, sessions

    u = get_user_model().objects.get(id=ids["user"])
    p = LearnerProfile.objects.get(user=u)
    # Bestand unverändert; „tested“ bleibt leer = alter Weg ohne Einstiegs-Checks
    assert (p.consolidate, p.tested) == ("L02", None)
    assert dict(LessonState.objects.filter(user=u).values_list("lesson_id", "status")) == {
        "L01": "learned",
        "L02": "skipped",
    }
    assert sorted(ReviewState.objects.filter(user=u).values_list("item_id", "skill", "interval")) == [
        ("L01:0", "rule", 4.0),
        ("casa", "produce", 8.0),
    ]
    # neue Tabellen starten leer, nichts wird erfunden
    assert not ScenarioState.objects.filter(user=u).exists() and not SoundStat.objects.filter(user=u).exists()
    assert not SpeedRun.objects.filter(user=u).exists()
    # die angefangene Sitzung bleibt eine Tagessitzung und lässt sich zu Ende bringen
    s = LearnSession.objects.get(id=ids["session"])
    assert (s.kind, s.scenario_id, s.unit, s.pos) == ("lesson", "", None, 1)
    assert sessions.start(u).id == s.id
    r = sessions.answer(u, s.id, 1, {"o": 0})
    assert r["ok"] is True and r["finished"] is True
    assert LessonState.objects.get(user=u, lesson_id="L03").status == "learned"
    # Planer läuft auf altem Profil (Festigen von L02 steht noch an), ohne Einstiegs-Check
    assert planner.plan(u, LearnerProfile.objects.get(user=u))["kind"] in ("consolidate", "lesson", "review")


# ---------- Stand „Aufgabe 18“ (1.1.1): Wortgarten und Inhaltspakete; noch ohne Lernstapel und Verbformen ----------

AUFGABE_18 = [("content", "0004_speech"), ("games", "0002_session_items"), ("learning", "0007_sound_stats")]


def seed_aufgabe_18(apps):
    User = apps.get_model("auth", "User")
    m = {n: apps.get_model("learning", n) for n in ("LearnerProfile", "ReviewState", "LearnSession")}
    Word, Cluster = apps.get_model("content", "Word"), apps.get_model("content", "Cluster")
    AudioClip = apps.get_model("content", "AudioClip")
    c = Cluster.objects.create(id="A1-K1", level="A1", title="Alt", blocks=[], scenarios=[], order=0)
    Word.objects.create(id="tener", es="tener", de=["haben"], wt="V", emoji="", cluster=c, order=0, extra={})
    AudioClip.objects.create(item_kind="word", item_id="tener", text="tener", voice="v", hash="h", file="k.mp3")
    u = User.objects.create(username="achtzehn", password="!")
    m["LearnerProfile"].objects.create(user=u, placed_on=timezone.localdate())
    m["ReviewState"].objects.create(user=u, item_kind="word", item_id="tener", skill="recognize", interval=9.0, reps=4)
    item = {"id": "tener", "es": "tener", "de": ["haben"], "a": ["tener"], "emoji": ""}
    s = m["LearnSession"].objects.create(
        user=u,
        day=timezone.localdate(),
        kind="words",
        tasks=[{"ch": "warm", "type": "vtype", "item": item}],
        stats={"right": 0, "total": 0, "p_right": 0, "p_total": 0, "adapted": False, "errors": {}},
    )
    return {"user": u.id, "session": s.id}


def verify_aufgabe_18(ids):
    from django.contrib.auth import get_user_model

    from apps.content.models import AudioClip, Card, Deck
    from apps.learning.models import ReviewState
    from apps.learning.services import decks, planner, sessions

    u = get_user_model().objects.get(id=ids["user"])
    st = ReviewState.objects.get(user=u)
    assert (st.item_id, st.skill, st.interval, st.reps) == ("tener", "recognize", 9.0, 4)
    assert AudioClip.objects.get().file == "k.mp3"  # gerenderte Stimmen bleiben
    assert not Deck.objects.exists() and not Card.objects.exists() and decks.overview(u)["decks"] == []
    assert planner.today(u)["free"] == {"forms": 0, "decks": 0}
    # die angefangene Wortrunde geht zu Ende, danach laufen die neuen Arten mit dem alten Heft
    assert sessions.start(u, "words").id == ids["session"]
    assert sessions.answer(u, ids["session"], 0, {"text": "tener"})["finished"] is True
    s = sessions.start(u, "forms", code="pres")
    assert {t["item"]["id"] for t in s.tasks} == {"tener:pres"}


RELEASES = [
    pytest.param(GRUNDGERUEST, seed_grundgeruest, verify_grundgeruest, id="grundgeruest"),
    pytest.param(AUFGABE_4, seed_aufgabe_4, verify_aufgabe_4, id="aufgabe-4"),
    pytest.param(AUFGABE_18, seed_aufgabe_18, verify_aufgabe_18, id="aufgabe-18"),
]


@pytest.mark.parametrize("baseline,seed,verify", RELEASES)
def test_upgrade_keeps_progress(baseline, seed, verify):
    from django.core.management import call_command

    from apps.content.services import catalog

    old = migrate(baseline)
    ids = seed(old)
    migrate(latest())
    # wie beim Start des Containers: nach den Migrationen die Inhalte neu importieren
    call_command("import_content", verbosity=0)
    catalog.invalidate()
    verify(ids)
