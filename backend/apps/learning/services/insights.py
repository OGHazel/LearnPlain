"""Auswertungen des Lernstands für die Fortschrittsseite (gelesen vom Modul progress):
Kann-Sätze, Spickzettel, Gedächtnis-Stufen, Baustellen und Zahlen."""

import random
from datetime import timedelta

from django.db.models import Count

from apps.content.services import catalog

from ..models import SoundStat, DayLog, ErrorLog, LearnerProfile, LearnSession, LessonState, ReviewState, ScenarioState
from . import clock, session_builder, tasks

SITE_DAYS = 14
SITE_MIN = 2  # ab so vielen Fehlern in 14 Tagen gilt ein Fehlercode als Baustelle
STAGES = [("neu", 2), ("waechst", 7), ("sitzt", 21), ("fest", None)]  # Intervall in Tagen, obere Grenze


def done_lessons(user) -> list[dict]:
    states = dict(LessonState.objects.filter(user=user).values_list("lesson_id", "status"))
    return [{**L, "status": states[L["id"]]} for L in catalog.lessons() if L["id"] in states]


def can(user) -> list[dict]:
    out = [
        {"text": L["can"], "source": "lesson", "placed": L["status"] == LessonState.SKIPPED}
        for L in done_lessons(user)
        if L.get("can")
    ]
    p = LearnerProfile.objects.filter(user=user).first()
    if p and p.check_passed:
        out.append({"text": "Nachprüfung der Lektionen bestanden", "source": "check", "placed": False})
    for sid in ScenarioState.objects.filter(user=user, done_on__isnull=False).values_list("scenario_id", flat=True):
        sc = catalog.scenario(sid)
        if sc and sc.get("can"):
            out.append({"text": sc["can"], "source": "scenario", "placed": False, "emoji": sc.get("emoji", "")})
    return out


def cheat(user) -> list[dict]:
    return [
        {"id": L["id"], "title": L["title"], "emoji": L.get("emoji", ""), "merk": L.get("merk")}
        for L in done_lessons(user)
        if L.get("merk")
    ]


def memory(user) -> dict:
    out = {name: 0 for name, _ in STAGES}
    for iv in ReviewState.objects.filter(user=user).values_list("interval", flat=True):
        out[next(name for name, top in STAGES if top is None or iv < top)] += 1
    out["total"] = sum(out.values())
    return out


def sites(user) -> list[dict]:
    since = clock.today() - timedelta(days=SITE_DAYS)
    rows = (
        ErrorLog.objects.filter(user=user, day__gte=since)
        .values("code")
        .annotate(n=Count("id"))
        .filter(n__gte=SITE_MIN)
        .order_by("-n", "code")
    )
    rng = random.Random(0)  # nur gezählt, nicht ausgeliefert
    return [
        {
            "code": r["code"],
            "label": tasks.CODES.get(r["code"], r["code"]),
            "count": r["n"],
            "repairable": len(session_builder.repair_tasks(user, r["code"], rng)) >= session_builder.REPAIR_MIN,
        }
        for r in rows[:5]
    ]


def numbers(user, last_speed: int | None) -> dict:
    right = total = 0
    for st in LearnSession.objects.filter(user=user).values_list("stats", flat=True):
        right += (st or {}).get("right", 0)
        total += (st or {}).get("total", 0)
    return {
        "days": DayLog.objects.filter(user=user).count(),
        "rate": round(100 * right / total) if total else None,
        "speed": last_speed,
    }


SOUND_SITE_MIN = 3
SOUND_SITE_RATE = 0.8


def sound_sites(user) -> list[dict]:
    """Laut-Baustellen: mindestens 3 Versuche und unter 80 % gelungen, schwächste zuerst."""
    sounds = catalog.speech().get("sounds", {})
    rows = [x for x in SoundStat.objects.filter(user=user, n__gte=SOUND_SITE_MIN) if x.ok / x.n < SOUND_SITE_RATE]
    rows.sort(key=lambda x: x.ok / x.n)
    return [
        {"id": x.sound, **sounds.get(x.sound, {}), "n": x.n, "ok": x.ok, "rate": round(100 * x.ok / x.n)} for x in rows
    ]
