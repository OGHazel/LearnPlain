"""Einstufung Frage für Frage. Je Lektion drei Fragen; erkannt ist sie ab zwei richtigen Antworten (gilt als
übersprungen, ihre Regelkarten kommen ab morgen verteilt in die Wiederholung). „Weiß ich nicht“ oder zweimal
hintereinander falsch beendet die Lektion sofort, sie bleibt offen.

Schnelldurchlauf: 15 gleichmäßig über den Kurs verteilte Lektionen; nach zwei nicht erkannten in Folge ist
Schluss, sonst raten sich Anfänger durch den ganzen Kurs. Was nicht gefragt wurde, bekommt später einen
Einstiegs-Check. Die Wiederholung („open“) fragt alle noch offenen Lektionen ab.

Der Server merkt sich nichts: Der Client schickt seine bisherigen Antworten mit, daraus ergibt sich die
nächste Frage. Wörter erkannter Lektionen werden nicht angelegt: sie kommen über spätere Lektionen und
Spiele, sonst blockiert eine Wiederholungslawine den Neustoff."""

import random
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


QUICK_LESSONS = 15
NEED_RIGHT = 2  # so viele richtige Antworten braucht eine Lektion
STOP_WRONG = 2  # so oft hintereinander falsch beendet die Lektion
STOP_LESSONS = 2  # so viele nicht erkannte Lektionen in Folge beenden den Schnelldurchlauf


def shown_options(user, it: dict) -> list[str]:
    """Antworten gemischt, je Nutzer und Frage immer gleich (der Index der Antwort bezieht sich darauf)."""
    out = list(it["o"])
    random.Random(f"{user.id}:{it['id']}").shuffle(out)
    return out


def _per_lesson(user, mode: str) -> dict[str, list[dict]]:
    """Gefragte Lektionen in Kursreihenfolge mit ihren Fragen."""
    per: dict[str, list[dict]] = {}
    for it in catalog.placement():
        per.setdefault(it["lesson"], []).append(it)
    order = [L["id"] for L in catalog.lessons() if L["id"] in per]
    if mode == "open":
        done = set(LessonState.objects.filter(user=user).values_list("lesson_id", flat=True))
        order = [lid for lid in order if lid not in done]
    elif len(order) > QUICK_LESSONS:  # die erste und die letzte sind dabei
        step = (len(order) - 1) / (QUICK_LESSONS - 1)
        order = [order[round(k * step)] for k in range(QUICK_LESSONS)]
    return {lid: per[lid] for lid in order}


def _walk(user, mode: str, answers: dict) -> dict:
    """Spielt die bisherigen Antworten nach: nächste Frage (oder None), erkannte und geprüfte Lektionen."""
    per = _per_lesson(user, mode)
    used = 0
    missed = 0  # nicht erkannte Lektionen in Folge
    tested: list[str] = []
    recognized: list[str] = []
    for pos, (lid, items) in enumerate(per.items(), 1):
        if mode == "quick" and missed >= STOP_LESSONS:
            break
        right = wrong_run = 0
        for number, it in enumerate(items, 1):
            if it["id"] not in answers:
                if used != len(answers):
                    raise ValueError("Die Antworten passen nicht zu den gestellten Fragen")
                question = {"id": it["id"], "s": it["s"], "o": shown_options(user, it)}
                at = {"lesson": pos, "lessons": len(per), "number": number, "per_lesson": len(items)}
                return {"question": question, **at, "recognized": recognized, "tested": tested}
            a = answers[it["id"]]
            used += 1
            if a is None:  # weiß ich nicht
                right = 0
                break
            if not 0 <= a < len(it["o"]):
                raise ValueError("Antwort außerhalb der Optionen")
            ok = shown_options(user, it)[a] == it["o"][it["a"]]
            right += ok
            wrong_run = 0 if ok else wrong_run + 1
            if wrong_run == STOP_WRONG:
                break
        tested.append(lid)
        if right >= NEED_RIGHT:
            recognized.append(lid)
            missed = 0
        else:
            missed += 1
    if used != len(answers):
        raise ValueError("Die Antworten passen nicht zu den gestellten Fragen")
    return {"question": None, "recognized": recognized, "tested": tested}


def next_question(user, answers: dict, mode: str = "quick") -> dict:
    return _walk(user, mode, answers)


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
    res = _walk(user, mode, answers)
    if res["question"]:
        raise ValueError("Die Einstufung ist noch nicht zu Ende")
    lessons = catalog.lessons()
    recognized = [L for L in lessons if L["id"] in res["recognized"]]
    day = clock.today()
    profile = placed or LearnerProfile(user=user, placed_on=day)
    profile.tested = sorted(set(profile.tested or []) | set(res["tested"]))
    skip_lessons(user, recognized, day)
    done = set(LessonState.objects.filter(user=user).values_list("lesson_id", flat=True))
    start = next((L["id"] for L in lessons if L["id"] not in done), None)
    if start is None and not profile.check_after:
        profile.check_after = day + timedelta(days=CHECK_DELAY_DAYS)
    profile.save()
    return {"recognized": [L["id"] for L in recognized], "start": start}
