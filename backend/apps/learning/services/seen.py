"""Wörter, die beim Üben nebenbei auftauchen: angetippte kommen als schwache Wörter ins Vokabelheft, selbst
geschriebene als geübte. So steht dort alles, womit jemand gearbeitet hat, nicht nur die Wörter der Lektionen.
Wie viele es sind, spielt für die Tagessitzung keine Rolle: Sie nimmt höchstens DAILY_WORDS (siehe garden.py)."""

from django.db import transaction

from apps.content.services import catalog

from ..models import ReviewState
from . import clock, reviews

SEEN_DAYS = 3  # richtig geschrieben: nächste Wiederholung frühestens in drei Tagen
PER_ANSWER = 8  # ein langer Aufsatz füllt das Heft nicht auf einmal


def _cards(user, wid: str):
    return ReviewState.objects.filter(user=user, item_kind="word", item_id=wid)


@transaction.atomic
def tap(user, form: str) -> dict:
    """Angetippt heißt nachgeschlagen. Neu: schwaches Wort, ab morgen in der Wiederholung. Schon im Heft: der
    Lernstand bleibt, die nächste Wiederholung rückt aber auf morgen vor (oft wird nur zum Anhören getippt).
    Der Abstand wächst dabei nur aus der wirklich vergangenen Zeit (srs.schedule)."""
    wid = catalog.word_id(form)
    if wid is None:
        return {"word": None, "new": False}
    cards = _cards(user, wid)
    new = not cards.exists()
    if new:
        reviews.add_new(user, "word", wid, reviews.RECOGNIZE, clock.day_offset(1))
        reviews.add_new(user, "word", wid, reviews.PRODUCE, clock.day_offset(2))
    else:
        cards.filter(due__gt=clock.day_offset(1)).update(due=clock.day_offset(1))
    return {"word": {"id": wid, "es": catalog.words()[wid]["es"]}, "new": new}


@transaction.atomic
def remember(user, ids) -> dict:
    """Selbst ausgesuchte Wörter merken: neue ab morgen in der Wiederholung, der Lernstand der anderen bleibt."""
    ids = list(dict.fromkeys(ids))
    if unknown := [i for i in ids if i not in catalog.words()]:
        raise ValueError(f"Unbekanntes Wort: {unknown[0]}")
    added = 0
    for wid in ids:
        added += not _cards(user, wid).exists()
        reviews.add_new(user, "word", wid, reviews.RECOGNIZE, clock.day_offset(1))
        reviews.add_new(user, "word", wid, reviews.PRODUCE, clock.day_offset(2))
    return {"added": added, "known": len(ids) - added}


def practiced(user, text: str, skip=()) -> int:
    """Selbst richtig geschriebene Wörter, die noch nicht im Heft stehen, als geübt anlegen."""
    ids = [i for i in catalog.word_ids(text) if i not in skip]
    known = set(
        ReviewState.objects.filter(user=user, item_kind="word", item_id__in=ids).values_list("item_id", flat=True)
    )
    n = 0
    for wid in [i for i in ids if i not in known][:PER_ANSWER]:
        due = clock.day_offset(SEEN_DAYS)
        for skill in (reviews.RECOGNIZE, reviews.PRODUCE):
            ReviewState.objects.get_or_create(
                user=user,
                item_kind="word",
                item_id=wid,
                skill=skill,
                defaults={"due": due, "interval": SEEN_DAYS, "reps": 1, "last_grade": 2},
            )
        n += 1
    return n
