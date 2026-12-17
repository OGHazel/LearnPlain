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
    ex = MigrationExecutor(connection)   # Graph nach dem Lauf neu lesen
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
        ReviewState.objects.create(user=u, item_kind="word", item_id=wid, due=now + timedelta(days=k),
                                   interval=float(k + 1), ease=2.3, reps=k + 1, lapses=k, last_grade=2)
    ReviewState.objects.create(user=other, item_kind="word", item_id="casa", due=now, interval=9.0)
    done = GameSession.objects.create(user=u, game="artikel", cluster="A1-K1", tier=1, finished=now,
                                      total=2, correct=1, duration_ms=5000)
    Attempt.objects.create(session=done, item_id="casa", correct=True)
    Attempt.objects.create(session=done, item_id="perro", correct=False)
    GameSession.objects.create(user=u, game="artikel", cluster="A1-K1", tier=1)   # angefangen, nicht beendet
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
        ("agua", "recognize", 3.0, 3, 2), ("casa", "recognize", 1.0, 1, 0), ("perro", "recognize", 2.0, 2, 1)]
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


RELEASES = [
    pytest.param(GRUNDGERUEST, seed_grundgeruest, verify_grundgeruest, id="grundgeruest"),
]


@pytest.mark.parametrize("baseline,seed,verify", RELEASES)
def test_upgrade_keeps_progress(baseline, seed, verify):
    old = migrate(baseline)
    ids = seed(old)
    migrate(latest())
    verify(ids)
