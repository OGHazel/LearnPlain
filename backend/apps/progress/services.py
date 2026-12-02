"""Fortschritt pro Cluster. Ergebnis liegt im Postgres-Cache, bis eine Runde endet."""
from django.core.cache import cache
from django.db.models import Count, Max
from django.utils import timezone

from apps.content import services as content
from apps.games.models import GameSession
from apps.learning.models import ReviewState
from apps.learning.srs import MASTERED_DAYS


def key(user):
    return f"progress:{user.id}:{content.version()}"


def invalidate(user):
    cache.delete(key(user))


def summary(user) -> dict:
    hit = cache.get(key(user))
    if hit is not None:
        return hit
    words = content.words()
    per = {}
    for row in ReviewState.objects.filter(user=user, item_kind="word").values("item_id", "interval"):
        w = words.get(row["item_id"])
        if not w:
            continue
        d = per.setdefault(w["cluster_id"], {"seen": 0, "mastered": 0})
        d["seen"] += 1
        d["mastered"] += row["interval"] >= MASTERED_DAYS
    games = (GameSession.objects.filter(user=user, finished__isnull=False)
             .values("cluster").annotate(rounds=Count("id"), best=Max("correct")))
    gmap = {g["cluster"]: g for g in games}
    out = {"clusters": [], "due": ReviewState.objects.filter(user=user, due__lte=timezone.now()).count()}
    for c in content.clusters():
        p = per.get(c["id"], {"seen": 0, "mastered": 0})
        out["clusters"].append({"id": c["id"], "words": c["word_count"], **p,
                                "rounds": gmap.get(c["id"], {}).get("rounds", 0)})
    cache.set(key(user), out, 600)
    return out
