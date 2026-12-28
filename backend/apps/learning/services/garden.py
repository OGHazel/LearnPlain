"""Wortgarten: Jedes Wort ist eine Pflanze und wächst mit dem Abstand der Wiederholungen: 🌱 Setzling, 🌿, 🌳, 🌲.
Die Tagessitzung gießt höchstens DAILY_WORDS Wörter. Wie viele wirklich dran wären, steht im Wörterbuch; dort
lassen sich die übrigen in Runden üben. So blockiert ein großer Wortschatz nie den neuen Stoff."""

from apps.content.services import catalog

from ..models import ReviewState
from . import clock, reviews

DAILY_WORDS = 12  # Wörter in der Tagessitzung
MAX_RULE_CARDS = 15  # Regelkarten in der Tagessitzung
WORD_ROUND = 20  # Wörter je Übungsrunde aus dem Wörterbuch
STAGES = (3, 7, 21)  # Abstand in Tagen, ab dem ein Wort die nächste Stufe erreicht (wie memoryIcon im Frontend)


def _watered_today(user) -> set[str]:
    """Wörter, die heute schon richtig beantwortet wurden. Ihre zweite Fähigkeit hat bis morgen Zeit."""
    return set(
        ReviewState.objects.filter(
            user=user,
            item_kind="word",
            last_grade__gt=0,
            updated__gte=clock.day_offset(0),
            updated__lt=clock.day_offset(1),
        ).values_list("item_id", flat=True)
    )


def urgency(st: ReviewState) -> tuple:
    """Sortierschlüssel für Fälliges: Zuerst, was gemessen an seinem Abstand am längsten wartet."""
    late = (clock.day_offset(0) - st.due).total_seconds() / 86400 / max(st.interval, 1)
    return (-late, st.interval, st.item_id)


def count_stages(intervals) -> list[int]:
    """Wie viele Setzlinge, Jungpflanzen, Jungbäume und große Bäume."""
    out = [0] * (len(STAGES) + 1)
    for interval in intervals:
        out[sum(interval >= at for at in STAGES)] += 1
    return out


def due_words(user, limit: int | None = None, days: int = 1) -> list[ReviewState]:
    """Heute fällige Wörter (days=2: bis morgen), je Wort eine Karte (die schwächere Fähigkeit) und höchstens
    einmal am Tag. Zuerst, was gemessen an seinem Abstand am längsten wartet:
    Ein Setzling vertrocknet schneller als ein Baum."""
    per: dict[str, ReviewState] = {}
    words = catalog.words()
    done = _watered_today(user) if days == 1 else set()
    for st in reviews.due_until(user, clock.day_offset(days)).filter(item_kind="word").order_by("interval", "-skill"):
        if st.item_id in words and st.item_id not in done:
            per.setdefault(st.item_id, st)
    out = sorted(per.values(), key=urgency)
    return out if limit is None else out[:limit]


def count_due(user, days: int = 1) -> int:
    return len(due_words(user, days=days))


def all_due(user, days: int = 1) -> tuple[int, int]:
    """(alle fälligen Regelkarten, alle fälligen Wörter). Karten aus Spielen kommen in keiner Sitzung vor."""
    rules = reviews.due_until(user, clock.day_offset(days)).filter(item_kind="rule").count()
    return rules, count_due(user, days)


def due_tomorrow(user) -> int:
    """So viele Wiederholungen bringt die Tagessitzung morgen mit."""
    rules, words = all_due(user, days=2)
    return min(rules, MAX_RULE_CARDS) + min(words, DAILY_WORDS)


def summary(user) -> dict:
    """Zahlen für das Wörterbuch. per_day: Wiederholungen, die dieser Wortschatz zurzeit im Schnitt am Tag kostet."""
    weakest: dict[str, float] = {}
    load: dict[str, float] = {}
    words = catalog.words()
    for wid, interval in ReviewState.objects.filter(user=user, item_kind="word").values_list("item_id", "interval"):
        if wid in words:
            weakest[wid] = min(interval, weakest.get(wid, interval))
            load[wid] = min(1, load.get(wid, 0) + 1 / max(interval, 1))  # höchstens einmal am Tag
    return {
        "stages": count_stages(weakest.values()),
        "total": len(weakest),
        "due": count_due(user),
        "daily": DAILY_WORDS,
        "round": WORD_ROUND,
        "per_day": max(1, round(sum(load.values()))) if load else 0,
    }
