"""Einstufung im Schnelldurchlauf: 15 ausgewählte Fragen ab Lektion 1, gleichmäßig über die
Lektionen verteilt (bei mehr als 15 Lektionen je eine aus 15 gestreuten Lektionen; dann gilt als
erkannt, was bis zur ersten falschen Antwort richtig war). Jede Lektion wird für sich entschieden: alle gestellten Fragen richtig = erkannt
(gilt als übersprungen, ihre Regelkarten kommen ab morgen verteilt in die Wiederholung). Alles andere
bleibt offen und wird geprüft, wenn es dran ist. Der Test lässt sich später mit allen Fragen der noch
offenen Lektionen wiederholen. Wörter erkannter Lektionen werden nicht angelegt: sie kommen über spätere
Lektionen und Spiele, sonst blockiert eine Wiederholungslawine den Neustoff."""

from datetime import timedelta

from django.db import transaction

from apps.content.services import catalog

from ..models import LearnerProfile, LessonState
from . import clock, reviews


class AlreadyPlaced(Exception):
    pass


class NotPlaced(Exception):
    pass


CHECK_DELAY_DAYS = 7
RULES_PER_DAY = 6


QUICK_COUNT = 15


def _spread() -> bool:
    """Mehr Lektionen mit Einstufungsfragen als Fragen im Schnelldurchlauf: dann wird gestreut."""
    return len({it["lesson"] for it in catalog.placement()}) > QUICK_COUNT


def _quick_items() -> list[dict]:
    """Bis 15 Lektionen: reihum je Lektion die nächste Frage, bis 15 erreicht sind. Mehr Lektionen:
    je eine Frage aus 15 gleichmäßig verteilten Lektionen, die erste und die letzte dabei, damit auch
    Fortgeschrittene erkannt werden. Ausgabe in Lektionsreihenfolge."""
    per: dict[str, list] = {}
    for it in catalog.placement():
        per.setdefault(it["lesson"], []).append(it)
    order = [L["id"] for L in catalog.lessons() if L["id"] in per]
    if _spread():
        step = (len(order) - 1) / (QUICK_COUNT - 1)
        order = [order[round(k * step)] for k in range(QUICK_COUNT)]
        per = {lid: per[lid][:1] for lid in order}
    picked: list[dict] = []
    for k in range(max((len(v) for v in per.values()), default=0)):
        for lid in order:
            if len(picked) < QUICK_COUNT and k < len(per[lid]):
                picked.append(per[lid][k])
    rank = {lid: i for i, lid in enumerate(order)}
    return sorted(picked, key=lambda it: (rank[it["lesson"]], it["id"]))


def _open_items(user) -> list[dict]:
    done = set(LessonState.objects.filter(user=user).values_list("lesson_id", flat=True))
    return [it for it in catalog.placement() if it["lesson"] not in done]


def items(user, mode: str) -> list[dict]:
    if mode == "quick":
        return _quick_items()
    if mode == "open":
        return _open_items(user)
    raise ValueError(f"Unbekannter Modus: {mode}")


def questions(user, mode: str = "quick") -> list[dict]:
    return [{"id": it["id"], "s": it["s"], "o": it["o"]} for it in items(user, mode)]


def is_placed(user) -> bool:
    return LearnerProfile.objects.filter(user=user).exists()


def skip_lessons(user, lessons: list[dict], day) -> None:
    n = 0
    for lesson in lessons:
        LessonState.objects.get_or_create(
            user=user, lesson_id=lesson["id"], defaults={"status": LessonState.SKIPPED, "day": day}
        )
        for i, _ in enumerate(lesson.get("srs", [])):
            reviews.add_new(user, "rule", f"{lesson['id']}:{i}", reviews.RULE, clock.day_offset(1 + n // RULES_PER_DAY))
            n += 1


@transaction.atomic
def place(user, answers: dict, mode: str = "quick") -> dict:
    placed = LearnerProfile.objects.select_for_update().filter(user=user).first()
    if (mode == "quick") == (placed is not None):
        raise AlreadyPlaced() if mode == "quick" else NotPlaced()
    asked = items(user, mode)
    if set(answers) != {it["id"] for it in asked}:
        raise ValueError("Die Antworten passen nicht zu den gestellten Fragen")
    for it in asked:
        a = answers[it["id"]]
        if a is not None and not 0 <= a < len(it["o"]):
            raise ValueError("Antwort außerhalb der Optionen")
    ok: dict[str, bool] = {}
    for it in asked:
        ok[it["lesson"]] = ok.get(it["lesson"], True) and answers[it["id"]] == it["a"]
    if mode == "quick" and _spread():
        # gestreut entscheidet je Lektion nur eine Frage: erkannt wird bis zum ersten Fehler, damit ein
        # Glückstreffer weit hinten keine Lektionen überspringt (Regel des Prototyps)
        seen_wrong = False
        for it in asked:
            seen_wrong = seen_wrong or not ok[it["lesson"]]
            ok[it["lesson"]] = ok[it["lesson"]] and not seen_wrong
    lessons = catalog.lessons()
    recognized = [L for L in lessons if ok.get(L["id"])]
    day = clock.today()
    profile = placed or LearnerProfile(user=user, placed_on=day)
    profile.tested = sorted(set(profile.tested or []) | {it["lesson"] for it in asked})
    skip_lessons(user, recognized, day)
    done = set(LessonState.objects.filter(user=user).values_list("lesson_id", flat=True))
    start = next((L["id"] for L in lessons if L["id"] not in done), None)
    if start is None and not profile.check_after:
        profile.check_after = day + timedelta(days=CHECK_DELAY_DAYS)
    profile.save()
    return {"recognized": [L["id"] for L in recognized], "start": start}
