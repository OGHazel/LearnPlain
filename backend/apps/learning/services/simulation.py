"""Zeitraffer (Vorbild: simulatePlan im Prototyp): der echte Planer über mehrere Tage, mit einem simulierten
Lerner, der meistens richtig antwortet. Alles läuft in einer Transaktion, die am Ende zurückgerollt wird:
Die echten Daten bleiben unverändert, auch wenn unterwegs Karten, Lektionen und Lerntage entstehen."""

import random
from datetime import timedelta

from django.db import transaction

from apps.content.services import catalog

from ..models import DayLog, LearnerProfile, LessonState
from . import clock, insights, planner, reviews, session_builder, srs, vocab

MAX_DAYS = 42
REVIEWS_PER_DAY = session_builder.MAX_WARM  # so viele fällige Karten nimmt auch eine echte Sitzung


class _Rollback(Exception):
    pass


class NotPlaced(Exception):
    pass


def _review_day(user, day, rng) -> tuple[int, int]:
    """Fällige Karten beantworten: Trefferchance steigt mit dem Intervall (wie im Prototyp)."""
    now = clock.start_of(day) + timedelta(hours=12)
    due = list(reviews.due_until(user, clock.start_of(day + timedelta(days=1))))
    rng.shuffle(due)
    old = grown = 0
    for st in due[:REVIEWS_PER_DAY]:
        old += 1
        ok = rng.random() < 0.7 + 0.05 * min(st.interval, 6)
        before = st.interval
        srs.schedule(st, 2 if ok else 0, now=now)
        st.save()
        grown += before < 7 <= st.interval
    return old, grown


def _lesson_day(user, profile, lesson, day, rng, row) -> None:
    words = vocab.pending_words(user, lesson, catalog.lessons())[:8]
    vocab.add_words(user, words)
    for i, _ in enumerate(lesson.get("srs", [])):
        reviews.add_new(user, "rule", f"{lesson['id']}:{i}", reviews.RULE, clock.day_offset(1))
    LessonState.objects.update_or_create(
        user=user, lesson_id=lesson["id"], defaults={"status": LessonState.LEARNED, "day": day}
    )
    acc = 0.62 + rng.random() * 0.35
    profile.consolidate = lesson["id"] if acc < 0.7 else ""
    row["neu"] += len(words) + len(lesson.get("choice", [])) + len(lesson.get("type", [])) + 2
    row["lesson"] = lesson["id"]
    row["events"].append(f"💡 neu: {lesson.get('emoji', '')} {lesson['title']}")
    if profile.consolidate:
        row["events"].append(f"Übungsquote {round(acc * 100)} % → morgen festigen statt Neues")


def simulate(user, days: int, seed=None) -> dict:
    rng = random.Random(seed)
    start = clock.today()
    rows, mem = [], None
    try:
        with transaction.atomic():
            profile = LearnerProfile.objects.select_for_update().filter(user=user).first()
            if profile is None:
                raise NotPlaced()
            for n in range(1, days + 1):
                day = start + timedelta(days=n - 1)
                if n % 7 == 0:
                    rows.append({"day": n, "date": day.isoformat(), "rest": True})
                    continue
                with clock.simulated(day):
                    plan = planner.plan(user, profile)
                    row = {
                        "day": n,
                        "date": day.isoformat(),
                        "rest": False,
                        "kind": plan["kind"],
                        "label": plan["label"],
                        "old": 0,
                        "neu": 0,
                        "events": [],
                        "lesson": None,
                    }
                    row["old"], grown = _review_day(user, day, rng)
                    if plan["kind"] in ("lesson", "entry") and plan["lesson"]:
                        _lesson_day(user, profile, catalog.lesson(plan["lesson"]["id"]), day, rng, row)
                        row["kind"] = "lesson"
                    elif plan["kind"] == "consolidate":
                        profile.consolidate = ""
                        row["events"].append(f"🔧 Festigungstag für {plan['lesson']['title']}")
                    elif plan["kind"] == "check":
                        passed = rng.random() < 0.7
                        profile.check_passed = profile.check_passed or passed
                        if not passed:
                            profile.check_after = day + timedelta(days=7)
                        row["events"].append(
                            "🎯 Nachprüfung " + ("bestanden 🏅" if passed else "knapp verfehlt → in 7 Tagen erneut")
                        )
                    else:
                        row["events"].append(plan["label"])  # sagt auch, wenn zu viele Karten fällig sind
                    if grown:
                        row["events"].append(f"🌱→🌳 {grown} Karte(n) gewachsen – nächste Wiederholung erst in 7 Tagen")
                    profile.save()
                    DayLog.objects.get_or_create(user=user, day=day)
                    rows.append(row)
            mem = insights.memory(user)
            raise _Rollback()
    except _Rollback:
        pass
    return {"days": rows, "memory": mem}
