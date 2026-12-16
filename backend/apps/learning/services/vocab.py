"""Wörter im Vokabelheft: getrennt geplant für Erkennen und Selbst-Sagen."""
from collections import Counter
from datetime import timedelta

from apps.content.services import audio, catalog

from ..models import ErrorLog, ReviewState
from . import clock, reviews


def task_item(wid: str) -> dict | None:
    """Wort als Aufgabe: Deutsch -> Spanisch tippen bzw. Spanisch -> Deutsch umdrehen."""
    w = catalog.words().get(wid)
    if not w:
        return None
    return {"id": wid, "es": w["es"], "de": w["de"], "wt": w["wt"], "emoji": w["emoji"], "a": [w["es"]], "accent": w["es"]}


def intro_item(wid: str) -> dict:
    w = catalog.words()[wid]
    return {"id": wid, "es": w["es"], "de": w["de"], "wt": w["wt"], "emoji": w["emoji"], "mn": w["mn"],
            "ex": [w["ex_es"], w["ex_de"]], "audio": audio.url("word", wid)}


def mc_item(wid: str, pool: list[str], rng) -> dict:
    """Spanisches Wort, drei deutsche Bedeutungen zur Auswahl."""
    words = catalog.words()
    w = words[wid]
    right = w["de"][0]
    others = [words[i]["de"][0] for i in pool if i != wid and i in words]
    others += [x["de"][0] for x in words.values() if x["cluster_id"] == w["cluster_id"] and x["wt"] == w["wt"]][:40]
    distract = [d for d in dict.fromkeys(others) if d != right]
    opts = [right] + rng.sample(distract, min(2, len(distract)))
    rng.shuffle(opts)
    return {"id": wid, "es": w["es"], "emoji": w["emoji"], "o": opts, "a": opts.index(right)}


def top_codes(user, days: int = 14, n: int = 2) -> list[str]:
    since = clock.today() - timedelta(days=days)
    c = Counter(ErrorLog.objects.filter(user=user, day__gt=since).values_list("code", flat=True))
    return [code for code, _ in c.most_common(n)]


def known_ids(user) -> set[str]:
    return set(ReviewState.objects.filter(user=user, item_kind="word").values_list("item_id", flat=True))


def pending_words(user, lesson: dict, lessons: list[dict]) -> list[str]:
    """Wörter, die für diese Lektion noch eingeführt werden müssen: zuerst die eigenen,
    dann liegengebliebene aus früheren Lektionen."""
    known = known_ids(user)
    own = [w for w in lesson.get("words", []) if w not in known]
    older = [w for L in lessons if L["seq"] < lesson["seq"] for w in L.get("words", []) if w not in known]
    return list(dict.fromkeys(own + older))


def add_words(user, ids) -> int:
    """Neue Wörter anlegen, versetzt fällig wie im Prototyp: Sagen ab morgen, Erkennen ab übermorgen
    (jedes zweite Wort einen Tag später). Gibt die Zahl der wirklich neuen Wörter zurück."""
    n = 0
    for k, wid in enumerate(ids):
        n += reviews.add_new(user, "word", wid, reviews.PRODUCE, clock.day_offset(1 + k % 2))
        reviews.add_new(user, "word", wid, reviews.RECOGNIZE, clock.day_offset(2 + k % 2))
    return n
