"""Tagessitzung: starten, fortsetzen, Antworten speichern und bewerten, abschließen.

Jede Antwort wird sofort gespeichert. Die Sitzung lässt sich jederzeit fortsetzen.
"""

import random
from datetime import timedelta
from typing import Any

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from apps.content.services import catalog

from ..models import Answer, DayLog, ErrorLog, LearnerProfile, LearnSession, LessonState, SoundStat
from . import (
    clock,
    decks,
    garden,
    insights,
    planner,
    reviews,
    seen,
    scenarios,
    session_builder,
    tasks,
    verb_forms,
    vocab,
)


class NotPlaced(Exception):
    pass


class AlreadyDone(Exception):
    pass


class Conflict(Exception):
    pass


FREE = ("learn", "forms", "deck")  # frei gewählt: ausgesuchte Wörter, Verbformen, Lernstapel
EXTRA = ("entry", "scenario", "prep", "repair", "pick", "words", "rule", "relearn", *FREE)  # keine Tagessitzung
CREATED_BY_ANSWER = ("form", "card")  # Lernstand entsteht mit der ersten Antwort, nicht erst am Ende
ADAPT_MIN_ANSWERS = 4
ADAPT_THRESHOLD = 0.7  # darunter: Zusatzaufgaben bzw. am Folgetag festigen
CHECK_PASS = 0.85
CHECK_DELAY_DAYS = 7
ENTRY_TASKS = session_builder.ENTRY_TASKS
ENTRY_PASS = 4  # von 5 richtig: Lektion gilt als erkannt
FOLLOWUP_TASKS = session_builder.FOLLOWUP_TASKS
FOLLOWUP_FAIL = 3  # so viele falsche im Nachschub: Lektion wiederholen anbieten


def chapters(task_list) -> list[str]:
    return list(dict.fromkeys(t["ch"] for t in task_list))


def public(s: LearnSession) -> dict:
    lesson = (catalog.lesson(s.lesson_id) or catalog.check(s.lesson_id)) if s.lesson_id and s.kind != "repair" else None
    sc = catalog.scenario(s.scenario_id) if s.scenario_id else None
    return {
        "id": s.id,
        "kind": s.kind,
        "pos": s.pos,
        "finished": s.finished_at is not None,
        "scenario": {"id": sc["id"], "title": sc["title"], "unit": s.unit, "units": len(sc["units"])}
        if sc and s.kind == "scenario"
        else ({"id": sc["id"], "title": sc["title"]} if sc else None),
        "repair": {"code": s.lesson_id, "label": tasks.CODES.get(s.lesson_id, s.lesson_id)}
        if s.kind == "repair"
        else None,
        "deck": decks.label(s.stats["choice"]["deck"]) if s.kind == "deck" else None,
        "lesson": {"id": lesson["id"], "title": lesson["title"], "emoji": lesson.get("emoji", "")} if lesson else None,
        "chapters": chapters(s.tasks),
        "tasks": [tasks.public(t) for t in s.tasks],
        "stats": s.stats,
    }


def get(user, sid: int) -> LearnSession | None:
    return LearnSession.objects.filter(user=user, id=sid).first()


@transaction.atomic
def start(
    user,
    kind: str = "daily",
    scenario_id: str = "",
    code: str = "",
    speak: bool = False,
    lesson_id: str = "",
    words=(),
    scope: str = "mine",
    deck_id: str = "",
) -> LearnSession:
    """Tagessitzung (Plan von heute) oder Szenario-Einheit bzw. Wort-Vorbereitung für ein Szenario.
    Eine angefangene Sitzung derselben Art wird fortgesetzt, auch über Mitternacht."""
    profile = LearnerProfile.objects.select_for_update().filter(user=user).first()
    if profile is None:
        raise NotPlaced()
    day = clock.today()
    if kind in ("scenario", "prep"):
        sc = catalog.scenario(scenario_id)
        if sc is None:
            raise LookupError()
        open_ = (
            LearnSession.objects.filter(user=user, finished_at__isnull=True, kind=kind, scenario_id=sc["id"])
            .order_by("-id")
            .first()
        )
        if open_:
            _skip_watered(user, open_)
            return open_
        rng = random.Random(f"{user.id}:{day}:{kind}:{sc['id']}")
        unit = scenarios.unit_to_play(user, sc) if kind == "scenario" else None
        built = (
            session_builder.scenario_tasks(user, sc, unit, rng)
            if unit is not None
            else session_builder.prep_tasks(user, sc, rng)
        )
        return LearnSession.objects.create(
            user=user, day=day, kind=kind, scenario_id=sc["id"], unit=unit, tasks=built, stats=_fresh_stats()
        )
    if kind == "pick":  # Lektion selbst gewählt: wie eine Tageslektion, aber als Zusatzsitzung
        lesson = catalog.lesson(lesson_id)
        if lesson is None:
            raise LookupError()
        # angefangene Sitzung zu dieser Lektion fortsetzen, auch eine Tagessitzung (keine zweite parallel)
        open_ = (
            LearnSession.objects.filter(
                user=user, finished_at__isnull=True, kind__in=("pick", "lesson"), lesson_id=lesson_id
            )
            .order_by("-id")
            .first()
        )
        if open_:
            return open_
        if LessonState.objects.filter(user=user, lesson_id=lesson_id).exists():
            raise Conflict("Diese Lektion hast du schon. Wiederholen geht unter „Fortschritt“ über den Spickzettel.")
        plan: dict[str, Any] = {"kind": "lesson", "lesson": {"id": lesson_id}, "chapters": planner.CHAPTERS["lesson"]}
        return LearnSession.objects.create(
            user=user,
            day=day,
            kind="pick",
            lesson_id=lesson_id,
            tasks=session_builder.build(user, plan, speak),
            stats=_fresh_stats(),
        )
    if kind in ("rule", "relearn"):  # Spickzettel: Regel üben oder die ganze Lektion noch einmal
        lesson = catalog.lesson(lesson_id)
        if lesson is None:
            raise LookupError()
        if not LessonState.objects.filter(user=user, lesson_id=lesson_id).exists():
            raise Conflict("Diese Lektion hast du noch nicht gelernt.")
        open_ = (
            LearnSession.objects.filter(user=user, finished_at__isnull=True, kind=kind, lesson_id=lesson_id)
            .order_by("-id")
            .first()
        )
        if open_:
            return open_
        if kind == "rule":
            reviews.add_rules(user, lesson, clock.day_offset(0))  # noch nicht gepflanzt, z. B. erkannte Lektion
            built = session_builder.rule_tasks(user, lesson, random.Random(f"{user.id}:{timezone.now().timestamp()}"))
        else:
            again: dict[str, Any] = {"kind": "lesson", "lesson": lesson, "chapters": planner.CHAPTERS["lesson"]}
            built = session_builder.build(user, again, speak)
        return LearnSession.objects.create(
            user=user, day=day, kind=kind, lesson_id=lesson_id, tasks=built, stats=_fresh_stats()
        )
    if kind == "repair":
        if code not in tasks.CODES:
            raise ValueError(f"Unbekannter Fehlercode: {code}")
        open_ = (
            LearnSession.objects.filter(user=user, finished_at__isnull=True, kind="repair", lesson_id=code)
            .order_by("-id")
            .first()
        )
        if open_:
            return open_
        nr = LearnSession.objects.filter(user=user, kind="repair", lesson_id=code).count()  # jedes Mal andere Aufgaben
        built = session_builder.repair_tasks(user, code, random.Random(f"{user.id}:{nr}:repair:{code}"))
        if len(built) < session_builder.REPAIR_MIN:
            raise Conflict("Für diese Baustelle gibt es noch zu wenig Übungsstoff aus deinen Lektionen.")
        # Fehlercode steht in lesson_id (kein eigenes Feld nötig)
        return LearnSession.objects.create(
            user=user, day=day, kind="repair", lesson_id=code, tasks=built, stats=_fresh_stats()
        )
    if kind == "words":  # Übungsrunde aus dem Wörterbuch
        open_ = LearnSession.objects.filter(user=user, finished_at__isnull=True, kind="words").order_by("-id").first()
        if open_:
            _skip_watered(user, open_)
            if open_.pos < len(open_.tasks):
                return open_
            open_.finished_at = timezone.now()  # alles Übrige ist schon erledigt: neue Runde statt einer leeren
            open_.save()
        built = session_builder.word_round(user, random.Random(f"{user.id}:{timezone.now().timestamp()}"))
        if not built:
            raise Conflict("Heute sind alle Wörter gegossen.")
        return LearnSession.objects.create(user=user, day=day, kind="words", tasks=built, stats=_fresh_stats())
    if kind in FREE:
        return _start_free(user, kind, list(dict.fromkeys(words)), code, scope, deck_id)
    if kind != "daily":
        raise ValueError(f"Unbekannte Art: {kind}")
    # Tagessitzung oder Einstiegs-Check (beides startet über den Tagesplan) fortsetzen
    open_ = (
        LearnSession.objects.filter(user=user, finished_at__isnull=True)
        .exclude(kind__in=[k for k in EXTRA if k != "entry"])
        .order_by("-id")
        .first()
    )
    if open_:
        _skip_watered(user, open_)
        return open_
    # Ein Einstiegs-Check oder ein Szenario zählt nicht als Tagessitzung
    if planner.daily_done(user):
        raise AlreadyDone()
    plan = planner.plan(user, profile)
    return LearnSession.objects.create(
        user=user,
        day=day,
        kind=plan["kind"],
        lesson_id=plan["lesson"]["id"] if plan["lesson"] else "",
        tasks=session_builder.build(user, plan, speak),
        stats=_fresh_stats(),
    )


def _start_free(user, kind: str, words: list[str], code: str, scope: str, deck_id: str) -> LearnSession:
    """Frei gewählte Runde. choice hält fest, was gewählt war: Nur dieselbe Wahl setzt eine angefangene Runde fort."""
    rng = random.Random(f"{user.id}:{timezone.now().timestamp()}")
    if kind == "deck" and deck_id not in catalog.decks():
        raise LookupError()
    choices: dict[str, dict[str, Any]] = {
        "learn": {"words": words},
        "forms": {"tense": code, "scope": scope},
        "deck": {"deck": deck_id},
    }
    choice = choices[kind]
    unfinished = LearnSession.objects.filter(user=user, finished_at__isnull=True, kind=kind).order_by("-id")
    if kind == "learn":  # die Lernseite öffnet immer die neueste Auswahl, ältere zählen nicht mehr
        open_ = unfinished.first()
        if open_ and words and open_.stats["choice"] != choice:
            open_ = None
    else:
        open_ = unfinished.filter(stats__choice=choice).first()
    if open_:
        return open_
    if kind == "learn":
        if not words:
            raise Conflict("Such dir erst Wörter aus.")
        seen.remember(user, words)  # gleich merken: Wer mittendrin aufhört, verliert seine Auswahl nicht
        built = session_builder.learn_tasks(user, words, rng)
    elif kind == "deck":
        built = [session_builder.practice_task(typ, it) for typ, it in decks.round_items(user, deck_id, rng)]
        if not built:
            raise Conflict("In diesem Stapel ist heute nichts mehr dran.")
    else:
        if code and code not in verb_forms.TITLES:
            raise ValueError(f"Unbekannte Zeit: {code}")
        built = [session_builder.practice_task("form", it) for it in verb_forms.round_items(user, code, scope, rng)]
        if not built:
            raise Conflict(
                "Du hast noch keine Verben im Heft. Nimm „Alle Verben“ oder such dir unter „Entdecken“ welche aus."
                if code
                else "Heute ist keine Form fällig."
            )
    return LearnSession.objects.create(
        user=user, day=clock.today(), kind=kind, tasks=built, stats={**_fresh_stats(), "choice": choice}
    )


def _skip_watered(user, s: LearnSession) -> None:
    """Beim Fortsetzen: fällige Wörter und Regelkarten weglassen, die inzwischen anderswo dran waren."""
    words = {st.item_id for st in garden.due_words(user)}
    rules = set(reviews.due_until(user, clock.day_offset(1)).filter(item_kind="rule").values_list("item_id", flat=True))

    def still_due(t: dict) -> bool:
        if t["type"] == "review":
            return t["item"]["card"] in rules
        return not t.get("review") or t["item"]["id"] in words  # review: war als fälliges Wort eingeplant

    rest = [t for t in s.tasks[s.pos :] if still_due(t)]
    if len(rest) < len(s.tasks) - s.pos:
        s.tasks = s.tasks[: s.pos] + rest
        s.save()


def _fresh_stats() -> dict:
    return {"right": 0, "total": 0, "p_right": 0, "p_total": 0, "adapted": False, "errors": {}}


def _insert_again(s: LearnSession, task: dict) -> None:
    last = max(k for k, t in enumerate(s.tasks) if t["ch"] == task["ch"])
    copy = {k: v for k, v in task.items() if k != "st"}
    s.tasks.insert(last + 1, {**copy, "again": True})


def _maybe_adapt(s: LearnSession) -> int:
    """Vor dem ersten „Anwenden“: Quote beim Üben unter 70 % -> drei leichtere Aufgaben einschieben."""
    st = s.stats
    nxt = s.tasks[s.pos] if s.pos < len(s.tasks) else None
    if (
        s.kind != "lesson"
        or st["adapted"]
        or not nxt
        or nxt["ch"] != "apply"
        or st["p_total"] < ADAPT_MIN_ANSWERS
        or st["p_right"] / st["p_total"] >= ADAPT_THRESHOLD
    ):
        return 0
    st["adapted"] = True
    extra = session_builder.easier_tasks(catalog.need_lesson(s.lesson_id), random.Random(s.id))
    s.tasks[s.pos : s.pos] = extra
    return len(extra)


SPEECH_PATHS = {"parrot": "/api/assess", "pair": "/api/pair", "vsay": "/api/stt"}
SPEECH_KEYS = {"parrot": "_assess", "pair": "_pair", "vsay": "_stt"}


def answer_speech(user, sid: int, index: int, audio) -> dict:
    """Aufnahme zu einer Sprech-Aufgabe: Der Server fragt den Aussprache-Dienst mit dem Text aus der
    Aufgabe und bewertet das Ergebnis selbst. Fehler des Dienstes verbrauchen keinen Versuch."""
    from apps.speech.services import proxy

    s = LearnSession.objects.filter(user=user, id=sid).first()
    if s is None:
        raise LookupError()
    if s.finished_at is not None or index != s.pos or index >= len(s.tasks):
        raise Conflict(f"Als Nächstes ist Aufgabe {s.pos} dran.")
    task = s.tasks[index]
    if task["type"] not in SPEECH_PATHS:
        raise tasks.BadAnswer("Diese Aufgabe nimmt keine Aufnahme an")
    it = task["item"]
    fields = {
        "parrot": lambda: {"text": it["es"]},
        "pair": lambda: {"a": it["a"]["es"], "b": it["b"]["es"]},
        "vsay": lambda: {},
    }[task["type"]]()
    result = proxy.forward(SPEECH_PATHS[task["type"]], fields, audio)  # Netzwerk ohne Sperre auf der Sitzung
    return answer(user, sid, index, {SPEECH_KEYS[task["type"]]: result}, trusted=True)


def _count_sounds(user, sounds: dict) -> None:
    for sid, ok in sounds.items():
        st, _ = SoundStat.objects.select_for_update().get_or_create(user=user, sound=sid[:8])
        st.n += 1
        st.ok += bool(ok)
        st.save()


@transaction.atomic
def answer(user, sid: int, index: int, value: dict, trusted: bool = False) -> dict:
    if not trusted:  # Prüfergebnisse des Aussprache-Dienstes setzt nur der Server (answer_speech)
        value = {k: v for k, v in value.items() if not str(k).startswith("_")}
    s = LearnSession.objects.select_for_update().filter(user=user, id=sid).first()
    if s is None:
        raise LookupError()
    if s.finished_at is not None:
        raise Conflict("Die Sitzung ist schon abgeschlossen.")
    if index != s.pos or index >= len(s.tasks):
        raise Conflict(f"Als Nächstes ist Aufgabe {s.pos} dran.")
    task = s.tasks[index]
    res = tasks.handle(task, value, is_word=catalog.is_word_form)  # BadAnswer -> 422, nichts gespeichert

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
        if kind in CREATED_BY_ANSWER:
            reviews.record(user, kind, item_id, grade, skill)
        else:
            reviews.record_if_exists(user, kind, item_id, grade, skill)
    if text := tasks.written(task, value, res):
        # Wörter, die diese Sitzung gerade einführt, legt erst ihr Abschluss an
        intro = {w["id"] for t in s.tasks if t["type"] == "vintro" for w in t["item"]["words"]}
        seen.practiced(user, text, skip=intro)
    if res.get("sounds"):
        _count_sounds(user, res["sounds"])
    if res.get("error_card"):
        reviews.add_new(user, "rule", task["ref"], reviews.RULE, clock.day_offset(1))
    Answer.objects.create(session=s, index=index, task_type=task["type"], given=value, ok=res["ok"])

    inserted = _followup(user, s, index, task, res)
    offer = _count_followup(s, task, res)
    if res.get("again"):
        _insert_again(s, task)
        inserted += 1
    out = {
        "ok": res["ok"],
        "done": res["done"],
        "feedback": res["feedback"],
        "finished": False,
        "result": None,
        "offer": offer,
    }
    if res["done"]:
        s.pos += 1
        inserted += _maybe_adapt(s)
    if s.pos >= len(s.tasks):
        out["result"] = finish(user, s)
        out["finished"] = True
    s.save()
    return {**out, "next": s.pos, "inserted": inserted}


def _finish_entry(user, s: LearnSession, profile: LearnerProfile, result: dict) -> dict:
    from .placement import skip_lessons

    st = s.stats
    passed = st["right"] >= ENTRY_PASS
    if passed:
        skip_lessons(user, [catalog.need_lesson(s.lesson_id)], clock.today())
    profile.tested = sorted(set(profile.tested or []) | {s.lesson_id})
    profile.save()
    result["entry"] = {"lesson": s.lesson_id, "passed": passed, "right": st["right"], "total": st["total"]}
    result["top_error"] = None
    result["due_tomorrow"] = garden.due_tomorrow(user)
    return result


def _followup(user, s: LearnSession, index: int, task: dict, res: dict) -> int:
    """Fehler bei Stoff einer abgehakten Lektion: 5 Prüfaufgaben derselben Lektion direkt dahinter."""
    lk = task.get("lk")
    failed = bool(res["log"]) or (res["done"] and res["count"] and not all(res["count"]))
    fus = s.stats.setdefault("followups", {})
    if not failed or not lk or task.get("followup") or lk in fus:
        return 0
    if not LessonState.objects.filter(user=user, lesson_id=lk).exists():
        return 0
    extra = session_builder.followup_tasks(
        catalog.need_lesson(lk), task["item"].get("code"), task["ch"], random.Random(f"{s.id}:{lk}"), skip=task["item"]
    )
    if not extra:
        return 0
    s.tasks[index + 1 : index + 1] = extra
    fus[lk] = {"right": 0, "wrong": 0, "total": len(extra)}
    return len(extra)


def _count_followup(s: LearnSession, task: dict, res: dict) -> dict | None:
    lk = task.get("followup")
    if not lk or not res["done"]:
        return None
    f = s.stats["followups"][lk]
    f["right" if (all(res["count"]) if res["count"] else res["ok"]) else "wrong"] += 1
    if f["right"] + f["wrong"] < f["total"] or f["wrong"] < FOLLOWUP_FAIL:
        return None
    s.stats.setdefault("offers", []).append(lk)
    return {"lesson": lk, "title": catalog.need_lesson(lk)["title"], "wrong": f["wrong"], "total": f["total"]}


@transaction.atomic
def repeat_lesson(user, lesson_id: str) -> dict:
    """„Ja, wiederholen“: Die Lektion gilt wieder als offen und kommt als nächste Tageslektion."""
    if not catalog.lesson(lesson_id):
        raise LookupError()
    profile = LearnerProfile.objects.select_for_update().filter(user=user).first()
    deleted, _ = LessonState.objects.filter(user=user, lesson_id=lesson_id).delete()
    if not deleted or profile is None:
        raise Conflict("Diese Lektion ist noch gar nicht abgehakt.")
    if profile.tested is not None:  # schon geprüft: kein Einstiegs-Check davor
        profile.tested = sorted(set(profile.tested) | {lesson_id})
    if profile.consolidate == lesson_id:
        profile.consolidate = ""
    profile.save()
    nxt = planner.next_lesson(user)
    return {"next": nxt["id"] if nxt else None}


def finish(user, s: LearnSession) -> dict:
    """Abschluss (Vorbild: finishSession im Prototyp): Lernstand, Karten, Wörter, Lerntag."""
    s.finished_at = timezone.now()
    st, day = s.stats, clock.today()
    profile = LearnerProfile.objects.select_for_update().get(user=user)
    pct = st["right"] / st["total"] if st["total"] else 1.0
    p_acc = st["p_right"] / st["p_total"] if st["p_total"] else 1.0
    lesson = (catalog.lesson(s.lesson_id) or catalog.check(s.lesson_id)) if s.lesson_id else None
    words = [w["id"] for t in s.tasks if t["type"] == "vintro" for w in t["item"]["words"]]
    result: dict[str, Any] = {"pct": round(100 * pct), "new_cards": 0, "can": None, "consolidate": False, "check": None}

    if s.kind == "entry":
        return _finish_entry(user, s, profile, result)
    if s.kind == "scenario":
        sc = catalog.need_scenario(s.scenario_id)
        result["scenario"] = scenarios.advance(user, sc, s.unit or 0)
        if result["scenario"]["done"]:
            result["can"] = sc.get("can")
    DayLog.objects.get_or_create(user=user, day=day)
    result["new_cards"] += vocab.add_words(user, words)
    if s.kind in ("lesson", "pick") and lesson:
        result["new_cards"] += reviews.add_rules(user, lesson, clock.day_offset(1))
        LessonState.objects.update_or_create(
            user=user, lesson_id=lesson["id"], defaults={"status": LessonState.LEARNED, "day": day}
        )
        result["can"] = lesson.get("can")
        if planner.next_lesson(user) is None and not profile.check_passed:
            profile.check_after = day + timedelta(days=CHECK_DELAY_DAYS)
    # Karten behalten ihre Größe, werden aber schon morgen geprüft. Der Status bleibt: Bei eingestuften Lektionen
    # gelten alle Wörter als bekannt, bei gelernten nur die mit Karte.
    if s.kind == "relearn" and lesson:
        tomorrow = clock.day_offset(1)
        result["new_cards"] += reviews.add_rules(user, lesson, tomorrow)
        reviews.rule_states(user, lesson).filter(due__gt=tomorrow).update(due=tomorrow)
        if p_acc < ADAPT_THRESHOLD and not profile.consolidate:  # Vorgemerktes nicht verdrängen
            profile.consolidate = s.lesson_id
            result["consolidate"] = True
    if s.kind in ("lesson", "pick", "consolidate"):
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
    if s.kind == "repair":  # bis hierher gelten Fehler als repariert (insights.sites)
        st["errors_to"] = ErrorLog.objects.filter(user=user).aggregate(m=Max("id"))["m"] or 0
        result["repair"] = {"done": insights.repaired(st, s.lesson_id), "goal": round(100 * insights.REPAIR_PASS)}
    if s.kind == "words":
        result["words_left"] = garden.count_due(user)
    if s.kind == "forms":
        result["left"] = verb_forms.count_due(user, st["choice"]["tense"])
    if s.kind == "deck":
        result["left"] = decks.count_left(user, st["choice"]["deck"])
    result["due_tomorrow"] = garden.due_tomorrow(user)
    return result
