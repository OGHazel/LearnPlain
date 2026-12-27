"""Tempo-Runde: 45 Sekunden schnelle Auswahl-Aufgaben aus gelernten Lektionen. Die Zeit misst der Client,
die Lösungen bleiben auf dem Server; Ergebnis als richtige Antworten pro Minute."""

import random

from django.db import transaction
from django.utils import timezone

from ..models import SpeedRun
from . import clock
from .insights import done_lessons
from .session_builder import shuffled

SECONDS = 45
ITEMS = 40
MIN_LESSONS = 2


class NotReady(Exception):
    pass


class Finished(Exception):
    pass


def new_round(user) -> dict:
    done = done_lessons(user)
    if len(done) < MIN_LESSONS:
        raise NotReady()
    pool = [x for L in done for x in L.get("mixed", []) + L.get("choice", []) if len(x.get("o", [])) <= 3]
    rng = random.Random()
    rng.shuffle(pool)
    run = SpeedRun.objects.create(user=user, day=clock.today(), items=[shuffled(x) for x in pool[:ITEMS]])
    return {"id": run.id, "seconds": SECONDS, "items": [{"s": x["s"], "o": x["o"]} for x in run.items]}


def solutions(run_id: int) -> list[int]:
    return [x["a"] for x in SpeedRun.objects.get(id=run_id).items]


@transaction.atomic
def finish(user, run_id: int, answers: list) -> dict:
    run = SpeedRun.objects.select_for_update().filter(user=user, id=run_id).first()
    if run is None:
        raise LookupError()
    if run.finished_at:
        raise Finished()
    if len(answers) > len(run.items):
        raise ValueError("Mehr Antworten als Aufgaben")
    for a, it in zip(answers, run.items, strict=False):
        if a is not None and not 0 <= a < len(it["o"]):
            raise ValueError("Antwort außerhalb der Optionen")
    prev = last_per_min(user)
    run.correct = sum(1 for a, it in zip(answers, run.items, strict=False) if a == it["a"])
    run.total = len(answers)
    run.finished_at = timezone.now()
    # echte Dauer zählt, mindestens die 45 Sekunden der Runde (früheres Abschicken ist kein Bonus)
    seconds = max(SECONDS, (run.finished_at - run.created).total_seconds())
    run.per_min = round(run.correct * 60 / seconds)
    run.save()
    return {"correct": run.correct, "total": run.total, "per_min": run.per_min, "prev": prev}


def last_per_min(user) -> int | None:
    run = SpeedRun.objects.filter(user=user, finished_at__isnull=False).order_by("-finished_at").first()
    return run.per_min if run else None
