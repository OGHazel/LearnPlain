"""Tagessitzung: starten, fortsetzen, Antworten speichern und bewerten, abschließen.

Jede Antwort wird sofort gespeichert. Die Sitzung lässt sich jederzeit fortsetzen.
"""
import random
from datetime import timedelta

from django.db import transaction
from django.utils import timezone

from apps.content.services import catalog

from ..models import Answer, DayLog, ErrorLog, LearnerProfile, LearnSession, LessonState
from . import clock, planner, reviews, session_builder, tasks, vocab


class NotPlaced(Exception):
    pass


class AlreadyDone(Exception):
    pass


class Conflict(Exception):
    pass


ADAPT_MIN_ANSWERS = 4
ADAPT_THRESHOLD = 0.7          # darunter: Zusatzaufgaben bzw. am Folgetag festigen
CHECK_PASS = 0.85
CHECK_DELAY_DAYS = 7


def chapters(task_list) -> list[str]:
    return list(dict.fromkeys(t["ch"] for t in task_list))


def public(s: LearnSession) -> dict:
    lesson = (catalog.lesson(s.lesson_id) or catalog.check(s.lesson_id)) if s.lesson_id else None
    return {"id": s.id, "kind": s.kind, "pos": s.pos, "finished": s.finished_at is not None,
            "lesson": {"id": lesson["id"], "title": lesson["title"], "emoji": lesson.get("emoji", "")} if lesson else None,
            "chapters": chapters(s.tasks), "tasks": [tasks.public(t) for t in s.tasks], "stats": s.stats}


def get(user, sid: int) -> LearnSession | None:
    return LearnSession.objects.filter(user=user, id=sid).first()


@transaction.atomic
def start(user) -> LearnSession:
    profile = LearnerProfile.objects.select_for_update().filter(user=user).first()
    if profile is None:
        raise NotPlaced()
    day = clock.today()
    # Offene Sitzung fortsetzen, auch wenn sie gestern begonnen wurde (Lernen über Mitternacht)
    open_ = LearnSession.objects.filter(user=user, finished_at__isnull=True).order_by("-id").first()
    if open_:
        return open_
    if LearnSession.objects.filter(user=user, day=day).exists():
        raise AlreadyDone()
    plan = planner.plan(user, profile)
    return LearnSession.objects.create(
        user=user, day=day, kind=plan["kind"], lesson_id=plan["lesson"]["id"] if plan["lesson"] else "",
        tasks=session_builder.build(user, plan),
        stats={"right": 0, "total": 0, "p_right": 0, "p_total": 0, "adapted": False, "errors": {}})


def _insert_again(s: LearnSession, task: dict) -> None:
    last = max(k for k, t in enumerate(s.tasks) if t["ch"] == task["ch"])
    copy = {k: v for k, v in task.items() if k != "st"}
    s.tasks.insert(last + 1, {**copy, "again": True})


def _maybe_adapt(s: LearnSession) -> int:
    """Vor dem ersten „Anwenden“: Quote beim Üben unter 70 % -> drei leichtere Aufgaben einschieben."""
    st = s.stats
    nxt = s.tasks[s.pos] if s.pos < len(s.tasks) else None
    if (s.kind != "lesson" or st["adapted"] or not nxt or nxt["ch"] != "apply"
            or st["p_total"] < ADAPT_MIN_ANSWERS or st["p_right"] / st["p_total"] >= ADAPT_THRESHOLD):
        return 0
    st["adapted"] = True
    extra = session_builder.easier_tasks(catalog.lesson(s.lesson_id), random.Random(s.id))
    s.tasks[s.pos:s.pos] = extra
    return len(extra)


@transaction.atomic
def answer(user, sid: int, index: int, value: dict) -> dict:
    s = LearnSession.objects.select_for_update().filter(user=user, id=sid).first()
    if s is None:
        raise LookupError()
    if s.finished_at is not None:
        raise Conflict("Die Sitzung ist schon abgeschlossen.")
    if index != s.pos or index >= len(s.tasks):
        raise Conflict(f"Als Nächstes ist Aufgabe {s.pos} dran.")
    task = s.tasks[index]
    res = tasks.handle(task, value, is_word=catalog.is_word_form)   # BadAnswer -> 422, nichts gespeichert

    day = clock.today()
    for code in res["log"]:
        ErrorLog.objects.create(user=user, code=code, day=day, session=s)
        s.stats["errors"][code] = s.stats["errors"].get(code, 0) + 1
    for ok in res["count"]:
        s.stats["total"] += 1
        s.stats["right"] += bool(ok)
        if task["ch"] == "practice":
            s.stats["p_total"] += 1
            s.stats["p_right"] += bool(ok)
    for kind, item_id, skill, grade in res.get("srs", []):
        reviews.record_if_exists(user, kind, item_id, grade, skill)
    if res.get("error_card"):
        reviews.add_new(user, "rule", task["ref"], reviews.RULE, clock.day_offset(1))
    Answer.objects.create(session=s, index=index, task_type=task["type"], given=value, ok=res["ok"])

    inserted = 0
    if res.get("again"):
        _insert_again(s, task)
        inserted += 1
    out = {"ok": res["ok"], "done": res["done"], "feedback": res["feedback"], "finished": False, "result": None}
    if res["done"]:
        s.pos += 1
        inserted += _maybe_adapt(s)
    if s.pos >= len(s.tasks):
        out["result"] = finish(user, s)
        out["finished"] = True
    s.save()
    return {**out, "next": s.pos, "inserted": inserted}


def finish(user, s: LearnSession) -> dict:
    """Abschluss (Vorbild: finishSession im Prototyp): Lernstand, Karten, Wörter, Lerntag."""
    s.finished_at = timezone.now()
    st, day = s.stats, clock.today()
    profile = LearnerProfile.objects.select_for_update().get(user=user)
    pct = st["right"] / st["total"] if st["total"] else 1.0
    p_acc = st["p_right"] / st["p_total"] if st["p_total"] else 1.0
    lesson = (catalog.lesson(s.lesson_id) or catalog.check(s.lesson_id)) if s.lesson_id else None
    words = [w["id"] for t in s.tasks if t["type"] == "vintro" for w in t["item"]["words"]]
    result = {"pct": round(100 * pct), "new_cards": 0, "can": None, "consolidate": False, "check": None}

    DayLog.objects.get_or_create(user=user, day=day)
    result["new_cards"] += vocab.add_words(user, words)
    if s.kind == "lesson":
        for i, _ in enumerate(lesson.get("srs", [])):
            result["new_cards"] += reviews.add_new(user, "rule", f"{lesson['id']}:{i}", reviews.RULE, clock.day_offset(1))
        LessonState.objects.update_or_create(user=user, lesson_id=lesson["id"],
                                             defaults={"status": LessonState.LEARNED, "day": day})
        result["can"] = lesson.get("can")
        if planner.next_lesson(user) is None and not profile.check_passed:
            profile.check_after = day + timedelta(days=CHECK_DELAY_DAYS)
    if s.kind in ("lesson", "consolidate"):
        profile.consolidate = s.lesson_id if p_acc < ADAPT_THRESHOLD else ""
        result["consolidate"] = bool(profile.consolidate)
    if s.kind == "check":
        passed = pct >= CHECK_PASS
        profile.check_passed = profile.check_passed or passed
        if not passed:
            profile.check_after = day + timedelta(days=CHECK_DELAY_DAYS)
        result["check"] = {"passed": passed, "pct": result["pct"], "goal": round(100 * CHECK_PASS)}
    profile.save()

    top = max(st["errors"].items(), key=lambda kv: kv[1], default=None)
    result["top_error"] = {"code": top[0], "label": tasks.CODES.get(top[0], top[0]), "count": top[1]} if top else None
    result["due_tomorrow"] = reviews.due_until(user, clock.day_offset(2)).count()
    return result
