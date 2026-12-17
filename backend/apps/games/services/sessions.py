"""Spielsitzungen: Runde starten, Ergebnis speichern, Statistiken."""

from django.db import transaction
from django.db.models import Count, Max
from django.utils import timezone

from apps.content.services import catalog
from apps.learning.services import reviews

from ..models import Attempt, GameSession
from . import round_builder


class NotFound(Exception):
    pass


class Invalid(ValueError):
    pass


def start_round(user, slot_id: int, tier: int) -> dict:
    slot = catalog.slot(slot_id)
    if not slot:
        raise NotFound("Spiel nicht gefunden")
    if tier not in slot["tiers"]:
        tier = slot["tiers"][0]
    base = {"game": slot["game"], "name": slot["name"], "focus": slot["focus"], "tier": tier, "params": slot["params"]}
    if not round_builder.is_playable(slot["game"]):
        return {**base, "session_id": None, "implemented": False, "items": []}
    items = round_builder.build(slot, tier, user)
    s = GameSession.objects.create(
        user=user,
        slot_id=slot["id"],
        game=slot["game"],
        cluster=slot["cluster_id"],
        tier=tier,
        total=len(items),
        items=[it["id"] for it in items],
    )
    return {**base, "session_id": s.id, "implemented": True, "items": items}


@transaction.atomic
def finish(user, session_id: int, attempts: list[dict], duration_ms: int) -> dict:
    # Sperre: doppeltes Abschicken (Doppel-Tipp, Wiederholung nach Netzfehler) zählt nur einmal
    s = GameSession.objects.select_for_update().filter(id=session_id, user=user).first()
    if not s:
        raise NotFound("Sitzung nicht gefunden")
    if s.finished:
        return {"correct": s.correct, "total": s.total, "best": s.correct, "wrong": []}
    ids = [a["item_id"] for a in attempts]
    allowed = set(s.items) if s.items else None  # ältere Sitzungen ohne gespeicherte IDs
    if allowed is not None and not set(ids) <= allowed:
        raise Invalid("Antworten zu Aufgaben, die nicht in dieser Runde waren")
    if len(ids) != len(set(ids)) or (allowed is not None and len(ids) > len(allowed)):
        raise Invalid("Jede Aufgabe darf nur einmal beantwortet werden")
    Attempt.objects.bulk_create(
        [
            Attempt(
                session=s,
                item_id=a["item_id"],
                correct=a["correct"],
                answer=a.get("answer", "")[:300],
                ms=a.get("ms", 0),
            )
            for a in attempts
        ]
    )
    kind = round_builder.ITEM_KIND.get(s.game, "word")
    for a in attempts:
        reviews.record(user, kind, a["item_id"], 2 if a["correct"] else 0)
    s.correct = sum(a["correct"] for a in attempts)
    s.total = len(attempts)
    s.duration_ms = duration_ms
    s.finished = timezone.now()
    s.save()
    best = (
        GameSession.objects.filter(
            user=user, game=s.game, cluster=s.cluster, tier=s.tier, finished__isnull=False
        ).aggregate(m=Max("correct"))["m"]
        or 0
    )
    return {
        "correct": s.correct,
        "total": s.total,
        "best": best,
        "wrong": [a["item_id"] for a in attempts if not a["correct"]],
    }


def rounds_per_cluster(user) -> dict[str, int]:
    rows = GameSession.objects.filter(user=user, finished__isnull=False).values("cluster").annotate(n=Count("id"))
    return {r["cluster"]: r["n"] for r in rows}


def last_finished_id(user) -> int:
    return GameSession.objects.filter(user=user, finished__isnull=False).aggregate(m=Max("id"))["m"] or 0
