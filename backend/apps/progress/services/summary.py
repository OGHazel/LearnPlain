"""Fortschritt pro Cluster. Liegt im Postgres-Cache; der Schlüssel enthält den letzten
Lernstand und die letzte Runde, wird also automatisch ungültig, sobald sich etwas ändert."""

from django.core.cache import cache

from apps.content.services import catalog
from apps.games.services import sessions
from apps.learning.services import garden, reviews


def _key(user) -> str:
    changed = reviews.last_change(user)
    stamp = changed.timestamp() if changed else 0  # Datumstext enthält Leerzeichen
    return f"progress2:{user.id}:{catalog.version()}:{sessions.last_finished_id(user)}:{stamp}"


def summary(user) -> dict:
    # fällig wird etwas auch, ohne dass sich ein Lernstand ändert: nicht aus dem Cache
    return {"due": sum(garden.all_due(user)), "clusters": _clusters(user)}


def _clusters(user) -> list[dict]:
    key = _key(user)
    hit = cache.get(key)
    if hit is not None:
        return hit
    words = catalog.words()
    per: dict[str, dict] = {}
    for item_id, interval in reviews.word_intervals(user).items():
        w = words.get(item_id)
        if not w:
            continue
        d = per.setdefault(w["cluster_id"], {"seen": 0, "mastered": 0})
        d["seen"] += 1
        d["mastered"] += reviews.is_mastered(interval)
    rounds = sessions.rounds_per_cluster(user)
    out = [
        {
            "id": c["id"],
            "words": c["word_count"],
            **per.get(c["id"], {"seen": 0, "mastered": 0}),
            "rounds": rounds.get(c["id"], 0),
        }
        for c in catalog.clusters()
    ]
    cache.set(key, out, 3600)
    return out
