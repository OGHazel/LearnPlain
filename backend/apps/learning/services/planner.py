"""Tagesplan: was heute dran ist (Vorbild: planToday im Prototyp)."""

from datetime import timedelta
from typing import Any

from apps.content.services import catalog

from ..models import DayLog, LearnerProfile, LearnSession, LessonState
from . import clock, decks, garden, scenarios, verb_forms, vocab

DAILY = ("lesson", "consolidate", "review", "check")  # Tagessitzung: höchstens eine pro Tag
MAX_DUE_FOR_NEW = 45  # mehr fällige Karten: heute kein neuer Stoff …
MAX_DAYS_WITHOUT_NEW = 3  # … außer die letzte neue Lektion ist so lange her: dann trotzdem Neues
NEW_WORDS_PER_DAY = 8
WEEK_GOAL = 5
CHAPTERS = {
    "lesson": ["neu", "practice", "apply"],
    "consolidate": ["practice", "apply"],
    "review": ["practice", "apply"],
    "check": ["check"],
    "entry": ["check"],
}


def next_lesson(user) -> dict | None:
    done = set(LessonState.objects.filter(user=user).values_list("lesson_id", flat=True))
    return next((L for L in catalog.lessons() if L["id"] not in done), None)


def lessons_with_status(user) -> list[dict]:
    """Alle Lektionen für die Karte: learned, skipped, next (heute bzw. als Nächstes) oder open."""
    states = dict(LessonState.objects.filter(user=user).values_list("lesson_id", "status"))
    nxt = next_lesson(user)
    return [
        {
            "id": L["id"],
            "title": L["title"],
            "emoji": L.get("emoji", ""),
            "cluster": L["cluster"],
            "block": L["block"],
            "can": L.get("can", ""),
            "status": states.get(L["id"]) or ("next" if nxt and L["id"] == nxt["id"] else "open"),
        }
        for L in catalog.lessons()
    ]


def days_since_new(user, profile) -> int:
    """Tage seit der letzten wirklich gelernten Lektion (eingestufte zählen nicht), sonst seit der Einstufung."""
    last = (
        LessonState.objects.filter(user=user, status=LessonState.LEARNED)
        .order_by("-day")
        .values_list("day", flat=True)
        .first()
    ) or profile.placed_on
    return (clock.today() - last).days


def plan(user, profile) -> dict[str, Any]:
    """Art der heutigen Sitzung mit Kapiteln; Grundlage für Anzeige und Sitzungsaufbau."""
    rules, words = garden.all_due(user)
    today_words = min(words, garden.DAILY_WORDS)
    due = min(rules, garden.MAX_RULE_CARDS) + today_words  # so viel nimmt die Sitzung wirklich
    backlog = rules + today_words  # sperrt neuen Stoff
    nxt = next_lesson(user)
    kind: str = "review"
    lesson: dict | None = None
    if nxt is None and not profile.check_passed and profile.check_after and clock.today() >= profile.check_after:
        kind, lesson = "check", catalog.checks()[0] if catalog.checks() else None
    elif profile.consolidate and catalog.lesson(profile.consolidate):
        kind, lesson = "consolidate", catalog.lesson(profile.consolidate)
    elif nxt is not None and (backlog <= MAX_DUE_FOR_NEW or days_since_new(user, profile) >= MAX_DAYS_WITHOUT_NEW):
        kind, lesson = "lesson", nxt
    if lesson is None:  # z. B. keine Nachprüfung im Inhalt: dann Wiederholung
        kind = "review"
    if kind == "lesson" and lesson and profile.tested is not None and lesson["id"] not in profile.tested:
        kind = "entry"  # nie geprüft: erst kurz testen, ob die Lektion schon sitzt
    new_words = (
        min(NEW_WORDS_PER_DAY, len(vocab.pending_words(user, lesson, catalog.lessons())))
        if kind == "lesson" and lesson
        else 0
    )
    title, emoji = (lesson["title"], lesson.get("emoji", "")) if lesson else ("", "")
    label = {
        "lesson": lambda: f"{emoji} {title} · {new_words} neue Wörter",
        "consolidate": lambda: f"🔧 Festigen: {title}",
        "check": lambda: f"🎯 {title}",
        "entry": lambda: f"🔎 Kurzer Check: {title} – kannst du das schon?",
        "review": lambda: (
            "🔁 Viele Wiederholungen – heute kein neuer Stoff"
            if backlog > MAX_DUE_FOR_NEW
            else "🔁 Wiederholen und festigen"
        ),
    }[kind]()
    return {
        "kind": kind,
        "label": label.strip(),
        "due": due,
        "due_words": today_words,
        "more_words": words - today_words,  # warten im Wörterbuch
        "new_words": new_words,
        "chapters": (["warm"] if due and kind != "entry" else []) + CHAPTERS[kind],
        "lesson": {"id": lesson["id"], "title": lesson["title"], "emoji": lesson.get("emoji", "")} if lesson else None,
    }


def daily_done(user) -> bool:
    """Tagessitzung von heute abgeschlossen? Wortrunden, Szenarien und Reparaturen zählen nur als Lerntag."""
    return LearnSession.objects.filter(user=user, day=clock.today(), kind__in=DAILY, finished_at__isnull=False).exists()


def week(user) -> dict:
    t = clock.today()
    monday = t - timedelta(days=t.weekday())
    days = [monday + timedelta(days=k) for k in range(7)]
    learned = set(DayLog.objects.filter(user=user, day__in=days).values_list("day", flat=True))
    return {
        "goal": WEEK_GOAL,
        "count": len(learned),
        "days": [{"date": d.isoformat(), "learned": d in learned, "today": d == t} for d in days],
    }


def today(user) -> dict:
    profile = LearnerProfile.objects.filter(user=user).first()
    if profile is None:
        return {"needs_placement": True}
    t = clock.today()
    return {
        "needs_placement": False,
        "day_no": (t - profile.placed_on).days + 1,
        "done": daily_done(user),
        "week": week(user),
        "plan": plan(user, profile),
        "due_tomorrow": garden.due_tomorrow(user),
        "scenario": scenarios.current(user),
        "free": {
            "forms": verb_forms.count_due(user),
            "decks": decks.count_due(user),
        },  # frei Gelerntes, das wieder dran ist
    }
