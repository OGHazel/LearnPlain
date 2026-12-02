"""Lesezugriff auf Inhalte mit Prozess-Cache.

Inhalte ändern sich nur beim Import. Deshalb liegen sie nach dem ersten Zugriff im Speicher;
der Schlüssel enthält die Importversion, ein neuer Import macht den Cache ungültig.
"""
from functools import lru_cache

from .models import Cluster, ContentImport, GameSlot, Puzzle, Word

# Spiele, die das Frontend schon kann. Neue Spiele hier eintragen, sobald sie gebaut sind.
PLAYABLE = {"artikel_swipe", "ff_falle", "satzpuzzle"}


def version() -> int:
    last = ContentImport.objects.order_by("-id").values_list("id", flat=True).first()
    return last or 0


def invalidate():
    _words.cache_clear()
    _puzzles.cache_clear()
    _clusters.cache_clear()


@lru_cache(maxsize=4)
def _words(ver: int) -> dict:
    return {w["id"]: w for w in Word.objects.values()}


@lru_cache(maxsize=4)
def _puzzles(ver: int) -> dict:
    return {p["id"]: p for p in Puzzle.objects.values()}


@lru_cache(maxsize=4)
def _clusters(ver: int) -> list:
    out = []
    for c in Cluster.objects.prefetch_related("slots__game"):
        out.append({
            "id": c.id, "level": c.level, "title": c.title, "blocks": c.blocks, "scenarios": c.scenarios,
            "word_count": c.words.count(),
            "slots": [{"id": s.id, "game": s.game_id, "name": s.game.name, "focus": s.focus, "tiers": s.tiers,
                       "auto": s.game.auto, "ready": s.game_id in PLAYABLE and bool(s.pool)} for s in c.slots.all()],
        })
    return out


def words() -> dict:
    return _words(version())


def puzzles() -> dict:
    return _puzzles(version())


def clusters() -> list:
    return _clusters(version())


def cluster(cid: str) -> dict | None:
    return next((c for c in clusters() if c["id"] == cid), None)


def slot(slot_id: int) -> GameSlot:
    return GameSlot.objects.select_related("game", "cluster").get(id=slot_id)


# ---- Audio: Zuordnung Inhalt -> URL, pro Prozess gecacht, Version liegt im Postgres-Cache
from django.core.cache import cache  # noqa: E402

from .models import AudioClip  # noqa: E402


def bump_audio():
    cache.set("audio_version", (cache.get("audio_version") or 0) + 1, None)


@lru_cache(maxsize=2)
def _audio(ver: int) -> dict:
    return {(k, i): f"/audio/{f}" for k, i, f in AudioClip.objects.values_list("item_kind", "item_id", "file")}


def audio_url(kind: str, item_id: str) -> str | None:
    return _audio(cache.get("audio_version") or 0).get((kind, item_id))
