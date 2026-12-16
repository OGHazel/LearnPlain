"""Wörter im Vokabelheft: getrennt geplant für Erkennen und Selbst-Sagen."""
from ..models import ReviewState
from . import clock, reviews


def known_ids(user) -> set[str]:
    return set(ReviewState.objects.filter(user=user, item_kind="word").values_list("item_id", flat=True))


def pending_words(user, lesson: dict, lessons: list[dict]) -> list[str]:
    """Wörter, die für diese Lektion noch eingeführt werden müssen: zuerst die eigenen,
    dann liegengebliebene aus früheren Lektionen."""
    known = known_ids(user)
    own = [w for w in lesson.get("words", []) if w not in known]
    older = [w for L in lessons if L["order"] < lesson["order"] for w in L.get("words", []) if w not in known]
    return list(dict.fromkeys(own + older))


def add_words(user, ids) -> int:
    """Neue Wörter anlegen, versetzt fällig wie im Prototyp: Sagen ab morgen, Erkennen ab übermorgen
    (jedes zweite Wort einen Tag später). Gibt die Zahl der wirklich neuen Wörter zurück."""
    n = 0
    for k, wid in enumerate(ids):
        n += reviews.add_new(user, "word", wid, reviews.PRODUCE, clock.day_offset(1 + k % 2))
        reviews.add_new(user, "word", wid, reviews.RECOGNIZE, clock.day_offset(2 + k % 2))
    return n
