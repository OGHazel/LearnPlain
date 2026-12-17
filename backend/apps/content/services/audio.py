"""Zuordnung Inhalt -> Audio-URL. Pro Prozess gecacht; die Version liegt im Postgres-Cache,
damit alle Worker nach einem Render-Lauf die neuen Dateien sehen."""

from functools import lru_cache

from django.core.cache import cache

from ..models import AudioClip


def bump() -> None:
    cache.set("audio_version", (cache.get("audio_version") or 0) + 1, None)


@lru_cache(maxsize=2)
def _audio(ver: int) -> dict:
    return {(k, i): f"/audio/{f}" for k, i, f in AudioClip.objects.values_list("item_kind", "item_id", "file")}


def url(kind: str, item_id: str) -> str | None:
    return _audio(cache.get("audio_version") or 0).get((kind, item_id))
