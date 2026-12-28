"""Auswertungen des Lernstands für die Fortschrittsseite (gelesen vom Modul progress):
Kann-Sätze, Spickzettel, Gedächtnis-Stufen, Baustellen und Zahlen."""

from collections import Counter
from datetime import timedelta

from apps.content.services import catalog

from ..models import SoundStat, DayLog, ErrorLog, LearnerProfile, LearnSession, LessonState, ReviewState, ScenarioState
from . import clock, reviews, session_builder, tasks

SITE_DAYS = 14
REPAIR_PASS = 0.8  # so viel richtig: Baustelle abgehakt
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
    """Spickzettel mit Größe (Abstand der schwächsten Regelkarte, None = noch nicht gepflanzt) und ob er dran ist."""
    cards = {
        i: (interval, due)
        for i, interval, due in ReviewState.objects.filter(user=user, item_kind="rule").values_list(
            "item_id", "interval", "due"
        )
    }
    tomorrow = clock.day_offset(1)
    out = []
    for L in done_lessons(user):
        if not L.get("merk"):
            continue
        own = [cards[i] for i in reviews.rule_ids(L) if i in cards]
        out.append(
            {
                "id": L["id"],
                "title": L["title"],
                "emoji": L.get("emoji", ""),
                "merk": L.get("merk"),
                "interval": min((interval for interval, _ in own), default=None),
                "due": any(due < tomorrow for _, due in own),
            }
        )
    return out


def memory(user) -> dict:
    out = {name: 0 for name, _ in STAGES}
    for iv in ReviewState.objects.filter(user=user).exclude(item_kind="card").values_list("interval", flat=True):
        out[next(name for name, top in STAGES if top is None or iv < top)] += 1
    out["total"] = sum(out.values())
    return out


def repaired(stats: dict, code: str) -> bool:
    """Reparatur gelungen: genug richtig, und der Fehler selbst kam kaum noch vor (fehlende Akzente gelten als richtig)."""
    total = stats.get("total", 0)
    slips = stats.get("errors", {}).get(code, 0)
    return total > 0 and stats["right"] / total >= REPAIR_PASS and slips / total <= 1 - REPAIR_PASS


def sites(user) -> dict[str, list[dict]]:
    """Offene und abgehakte Baustellen. Eine gelungene Reparatur hakt ab; danach zählen nur neue Fehler."""
    since = clock.today() - timedelta(days=SITE_DAYS)
    errors = list(ErrorLog.objects.filter(user=user, day__gte=since).values_list("id", "code", "session_id"))
    fixed: dict[str, int] = {}  # Fehlercode -> letzter Fehler, den eine gelungene Reparatur abhakt
    repairs = LearnSession.objects.filter(user=user, kind="repair", finished_at__isnull=False, day__gte=since)
    for sid, code, stats in repairs.order_by("id").values_list("id", "lesson_id", "stats"):
        if repaired(stats or {}, code):
            # ältere Reparaturen haben sich den letzten Fehler nicht gemerkt: dann zählt, welche Sitzung früher begann
            old = max((eid for eid, _, esid in errors if (esid or 0) <= sid), default=0)
            fixed[code] = stats.get("errors_to", old)
    count: Counter[str] = Counter()
    for eid, code, _ in errors:
        count[code] += eid > fixed.get(code, 0)
    name = lambda code: {"code": code, "label": tasks.CODES.get(code, code)}  # noqa: E731
    rows = sorted(((n, code) for code, n in count.items() if n >= SITE_MIN), key=lambda x: (-x[0], x[1]))[:5]
    return {
        "open": [{**name(code), "count": n, "repairable": session_builder.can_repair(user, code)} for n, code in rows],
        "done": [name(code) for code in sorted(fixed) if count[code] < SITE_MIN],
    }


def numbers(user, last_speed: int | None) -> dict:
    right = total = 0
    spanish = LearnSession.objects.filter(user=user).exclude(kind="deck")  # Stapel haben andere Themen
    for st in spanish.values_list("stats", flat=True):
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
