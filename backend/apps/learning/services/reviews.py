"""Lernstände lesen und schreiben. Andere Module nutzen nur diese Funktionen."""

from django.db.models import Max
from django.utils import timezone

from ..models import ReviewState
from .srs import MASTERED_DAYS, schedule


RECOGNIZE, PRODUCE, RULE = ReviewState.RECOGNIZE, ReviewState.PRODUCE, ReviewState.RULE


def _review(st: ReviewState, grade: int) -> None:
    # updated setzt nur save(), also eine Antwort; Antippen (update) lässt es stehen
    elapsed = (timezone.localdate() - timezone.localtime(st.updated).date()).days
    schedule(st, grade, elapsed=elapsed)
    st.save()


def record(user, item_kind: str, item_id: str, grade: int, skill: str = RECOGNIZE) -> dict:
    st, _ = ReviewState.objects.get_or_create(user=user, item_kind=item_kind, item_id=item_id, skill=skill)
    _review(st, grade)
    return {"item_id": st.item_id, "due": st.due, "interval": st.interval}


def record_if_exists(user, item_kind: str, item_id: str, grade: int, skill: str) -> bool:
    """Wie record, aber nur für Karten, die schon in der Wiederholung sind (neue Wörter einer
    Lektion kommen erst beim Abschluss dazu)."""
    st = ReviewState.objects.filter(user=user, item_kind=item_kind, item_id=item_id, skill=skill).first()
    if st is None:
        return False
    _review(st, grade)
    return True


def add_new(user, item_kind: str, item_id: str, skill: str, due) -> bool:
    """Legt einen Lernstand an, falls es ihn noch nicht gibt. Vorhandene bleiben unverändert."""
    _, created = ReviewState.objects.get_or_create(
        user=user, item_kind=item_kind, item_id=item_id, skill=skill, defaults={"due": due}
    )
    return created


def rule_ids(lesson: dict) -> list[str]:
    """Regelkarten einer Lektion (ihr Spickzettel)."""
    return [f"{lesson['id']}:{n}" for n in range(len(lesson.get("srs", [])))]


def rule_states(user, lesson: dict):
    return ReviewState.objects.filter(user=user, item_kind="rule", item_id__in=rule_ids(lesson))


def add_rules(user, lesson: dict, due) -> int:
    return sum(add_new(user, "rule", i, RULE, due) for i in rule_ids(lesson))


def due_ids(user, item_kind: str, candidates=None, limit: int = 50) -> list[str]:
    """Fällige IDs für Spiele. Bei Wörtern zählt nur „Erkennen“ (Spiele üben das Erkennen)."""
    qs = ReviewState.objects.filter(user=user, item_kind=item_kind, due__lte=timezone.now()).order_by("due")
    if item_kind == "word":
        qs = qs.filter(skill=RECOGNIZE)
    if candidates is not None:
        qs = qs.filter(item_id__in=list(candidates))
    return list(qs.values_list("item_id", flat=True)[:limit])


def due_until(user, until):
    """Lernstände, die vor `until` fällig sind (z. B. Beginn von morgen = heute fällig)."""
    return ReviewState.objects.filter(user=user, due__lt=until)


def word_intervals(user) -> dict[str, float]:
    """item_id -> Intervall in Tagen, für alle gesehenen Wörter."""
    return dict(
        ReviewState.objects.filter(user=user, item_kind="word", skill=RECOGNIZE).values_list("item_id", "interval")
    )


def is_mastered(interval: float) -> bool:
    return interval >= MASTERED_DAYS


def last_change(user):
    """Zeitpunkt der letzten Änderung (für Cache-Schlüssel anderer Module)."""
    return ReviewState.objects.filter(user=user).aggregate(m=Max("updated"))["m"]
