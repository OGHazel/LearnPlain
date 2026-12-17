"""Einstufung: Die erste falsche Antwort bestimmt die Startlektion. Alles davor gilt als
übersprungen; die Regelkarten kommen ab morgen zur Kontrolle in die Wiederholung, verteilt auf
mehrere Tage. Wörter übersprungener Lektionen werden nicht angelegt: sie kommen über spätere
Lektionen (liegengebliebene Wörter) und Spiele, sonst blockiert eine Wiederholungslawine den Neustoff."""
from datetime import timedelta

from django.db import transaction

from apps.content.services import catalog

from ..models import LearnerProfile, LessonState
from . import clock, reviews


class AlreadyPlaced(Exception):
    pass


CHECK_DELAY_DAYS = 7
RULES_PER_DAY = 6


def questions() -> list[dict]:
    return [{"s": it["s"], "o": it["o"]} for it in catalog.placement()]


def is_placed(user) -> bool:
    return LearnerProfile.objects.filter(user=user).exists()


def skip_lessons(user, lessons: list[dict], day) -> None:
    n = 0
    for lesson in lessons:
        LessonState.objects.get_or_create(user=user, lesson_id=lesson["id"],
                                          defaults={"status": LessonState.SKIPPED, "day": day})
        for i, _ in enumerate(lesson.get("srs", [])):
            reviews.add_new(user, "rule", f"{lesson['id']}:{i}", reviews.RULE, clock.day_offset(1 + n // RULES_PER_DAY))
            n += 1


@transaction.atomic
def place(user, answers: list) -> dict:
    items = catalog.placement()
    if len(answers) != len(items):
        raise ValueError(f"Es werden {len(items)} Antworten erwartet")
    for a, it in zip(answers, items):
        if a is not None and not 0 <= a < len(it["o"]):
            raise ValueError("Antwort außerhalb der Optionen")
    if LearnerProfile.objects.select_for_update().filter(user=user).exists():
        raise AlreadyPlaced()
    first_wrong = next((i for i, (a, it) in enumerate(zip(answers, items)) if a != it["a"]), None)
    lessons = catalog.lessons()
    start = items[first_wrong]["lesson"] if first_wrong is not None else None
    start_order = next((L["seq"] for L in lessons if L["id"] == start), None)
    skipped = [L for L in lessons if start_order is None or L["seq"] < start_order]
    day = clock.today()
    profile = LearnerProfile(user=user, placed_on=day)
    if start is None:
        profile.check_after = day + timedelta(days=CHECK_DELAY_DAYS)
    profile.save()
    skip_lessons(user, skipped, day)
    return {"start": start, "skipped": [L["id"] for L in skipped]}
