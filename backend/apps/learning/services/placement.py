"""Einstufung: Die erste falsche Antwort bestimmt die Startlektion. Alles davor gilt als
übersprungen; die Regelkarten kommen ab morgen zur Kontrolle in die Wiederholung."""
from datetime import timedelta

from django.db import transaction

from apps.content.services import catalog

from ..models import LearnerProfile, LessonState
from . import clock, reviews, vocab


class AlreadyPlaced(Exception):
    pass


CHECK_DELAY_DAYS = 7


def questions() -> list[dict]:
    return [{"s": it["s"], "o": it["o"]} for it in catalog.placement()]


def is_placed(user) -> bool:
    return LearnerProfile.objects.filter(user=user).exists()


def skip_lesson(user, lesson: dict, day) -> None:
    LessonState.objects.get_or_create(user=user, lesson_id=lesson["id"],
                                      defaults={"status": LessonState.SKIPPED, "day": day})
    for i, _ in enumerate(lesson.get("srs", [])):
        reviews.add_new(user, "rule", f"{lesson['id']}:{i}", reviews.RULE, clock.day_offset(1))
    vocab.add_words(user, lesson.get("words", []))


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
    start_order = next((L["order"] for L in lessons if L["id"] == start), None)
    skipped = [L for L in lessons if start_order is None or L["order"] < start_order]
    day = clock.today()
    profile = LearnerProfile(user=user, placed_on=day)
    if start is None:
        profile.check_after = day + timedelta(days=CHECK_DELAY_DAYS)
    profile.save()
    for L in skipped:
        skip_lesson(user, L, day)
    return {"start": start, "skipped": [L["id"] for L in skipped]}
