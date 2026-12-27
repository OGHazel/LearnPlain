"""Zuordnung Inhalt -> Audio-URL. Pro Prozess gecacht; die Version liegt im Postgres-Cache,
damit alle Worker nach einem Render-Lauf die neuen Dateien sehen."""

import re
import time
from functools import lru_cache

from django.core.cache import cache

from ..models import AudioClip


def bump() -> None:
    cache.set("audio_version", time.time_ns(), None)


def _version() -> int:
    """Hat der Cache die Version verdrängt, gibt es eine neue: lieber einmal zu viel laden als alte Clips zeigen."""
    return cache.get_or_set("audio_version", time.time_ns, None)


@lru_cache(maxsize=2)
def _audio(ver: int) -> dict:
    return {(k, i): f"/audio/{f}" for k, i, f in AudioClip.objects.values_list("item_kind", "item_id", "file")}


def url(kind: str, item_id: str) -> str | None:
    return _audio(_version()).get((kind, item_id))


@lru_cache(maxsize=2)
def _by_text(ver: int) -> dict:
    return {t: f"/audio/{f}" for t, f in AudioClip.objects.values_list("text", "file")}


def spoken(es: str) -> str:
    """„la carta (Brief)“ -> „la carta“ (so wird gerendert und so wird gesucht)"""
    return re.sub(r"\s*\([^)]*\)", "", es).strip()


def url_for_text(text: str) -> str | None:
    """Clip zu einem Text, auch in der Anzeigeform mit Hinweis in Klammern."""
    return _by_text(_version()).get(spoken(text))
