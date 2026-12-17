"""Baut die Aufgaben einer Tagessitzung aus dem Plan (Vorbild: startSession im Prototyp).

Kapitel: warm (fällige Wiederholungen) · neu (Wörter, Erklärung, Beobachten, Verstehen) ·
practice (Tippen, Satzbau, Gemischtes mit Altem, Wörter) · apply (Lesen, Schreiben) · check.
"""
import math
import random

from apps.content.services import catalog

from ..models import LessonState
from . import clock, reviews, tasks, vocab

MAX_RULE_CARDS = 15
MAX_WARM = 28
NEW_WORDS = 8


def _t(ch, typ, item, **kw):
    return {"ch": ch, "type": typ, "item": item, **kw}


def done_lessons(user) -> list[dict]:
    ids = set(LessonState.objects.filter(user=user).values_list("lesson_id", flat=True))
    return [L for L in catalog.lessons() if L["id"] in ids]


def warm_tasks(user, rng) -> list[dict]:
    until = clock.day_offset(1)
    due = list(reviews.due_until(user, until).order_by("due"))
    out = []
    for st in [s for s in due if s.item_kind == "rule"][:MAX_RULE_CARDS]:
        it = tasks.card_item(st.item_id)
        if not it:
            continue
        if it.get("vars"):   # Karte mit Varianten: jedes Mal ein anderer Satz zur gleichen Regel
            p, a = it["vars"][st.reps % len(it["vars"])]
            it = {**{k: v for k, v in it.items() if k != "vars"}, "p": p, "a": [a], "accent": a}
        out.append(_t("warm", "review", it))
    words = []
    for st in [s for s in due if s.item_kind == "word"]:
        w = vocab.task_item(st.item_id)
        if w:
            words.append(_t("warm", "vflip" if st.skill == reviews.RECOGNIZE else "vtype", w, review=True))
    rng.shuffle(words)
    out += words[:max(0, MAX_WARM - len(out))]
    syn = vocab.syn_candidates(user)
    if syn:
        out.append(_t("warm", "vsyn", vocab.syn_item(rng.choice(syn))))
    rng.shuffle(out)
    return out


def old_items(user, lesson: dict, rng) -> list[dict]:
    """Material aus früheren Lektionen für die gemischte Phase, häufige Fehlercodes zuerst."""
    top = vocab.top_codes(user)
    items = []
    for L in done_lessons(user):
        if L["seq"] >= lesson["seq"]:
            continue
        items += [("choice", x) for x in L.get("mixed", []) + [c for c in L.get("choice", []) if len(c["o"]) <= 3]]
        items += [("type", x) for x in L.get("type", [])]
    rng.shuffle(items)
    items.sort(key=lambda x: x[1].get("code") not in top)
    return items


def mixed(user, lesson, rng) -> list[dict]:
    cur = [("choice", x) for x in lesson.get("mixed", [])]
    rng.shuffle(cur)
    old = old_items(user, lesson, rng)[:max(2, math.ceil(len(cur) * 0.8))]
    out = []
    while cur or old:
        if cur:
            out.append(cur.pop(0))
        if old:
            out.append(old.pop(0))
    return [_t("practice", typ, it) for typ, it in out]


def word_tasks(user, ids, rng, intro=True) -> tuple[list, list]:
    """Einführung + Auswahl (Kapitel neu) und Eintippen (Kapitel practice) für neue Wörter."""
    items = [w for w in (vocab.task_item(i) for i in ids) if w]
    if not items:
        return [], []
    neu = [_t("neu" if intro else "practice", "vintro", {"words": [vocab.intro_item(w["id"]) for w in items]})]
    for w in rng.sample(items, len(items)):
        neu.append(_t("neu" if intro else "practice", "vmc", vocab.mc_item(w["id"], ids, rng)))
    practice = [_t("practice", "vtype", w) for w in rng.sample(items, len(items))]
    return neu, practice


def build(user, plan: dict) -> list[dict]:
    rng = random.Random(f"{user.id}:{clock.today()}:{plan['kind']}")
    out = warm_tasks(user, rng) if "warm" in plan["chapters"] else []
    kind = plan["kind"]
    lesson = (catalog.check if kind == "check" else catalog.lesson)(plan["lesson"]["id"]) if plan.get("lesson") else None
    lid = lesson["id"] if lesson else ""

    if kind == "lesson":
        words = vocab.pending_words(user, lesson, catalog.lessons())[:NEW_WORDS]
        w_neu, w_practice = word_tasks(user, words, rng)
        out += w_neu
        out.append(_t("neu", "theory", {"title": lesson["title"], "blocks": lesson["theory"], "merk": lesson.get("merk")}))
        out.append(_t("neu", "notice", lesson["notice"]))
        out += [_t("neu", "choice", x) for x in lesson.get("choice", [])]
        out += [_t("practice", "type", x, ref=f"{lid}:type:{i}") for i, x in enumerate(lesson.get("type", []))]
        out += [_t("practice", "order", x) for x in lesson.get("order", [])]
        mix = mixed(user, lesson, rng)
        while mix or w_practice:
            out += mix[:2]
            mix = mix[2:]
            if w_practice:
                out.append(w_practice.pop(0))
        out.append(_t("apply", "read", lesson["read"]))
        out.append(_t("apply", "write", lesson["write"]))
    elif kind == "consolidate":
        words = vocab.pending_words(user, lesson, catalog.lessons())[:4]
        w_neu, w_practice = word_tasks(user, words, rng, intro=False)
        out += w_neu
        types = [_t("practice", "type", x, ref=f"{lid}:type:{i}") for i, x in enumerate(lesson.get("type", []))]
        rng.shuffle(types)
        out += types + mixed(user, lesson, rng) + w_practice
        out.append(_t("apply", "write", lesson["write"], repeat=True))
    elif kind == "check":
        ch = [_t("check", "choice", x, test=True) for x in lesson["choice"]]
        ty = [_t("check", "type", x, test=True) for x in lesson["type"]]
        rng.shuffle(ch)
        rng.shuffle(ty)
        out += ch + ty + [_t("check", "write", lesson["write"])]
    else:
        done = done_lessons(user)
        pool = [x for L in done for x in L.get("mixed", []) + [c for c in L.get("choice", []) if len(c["o"]) <= 3]]
        top = vocab.top_codes(user)
        rng.shuffle(pool)
        pool.sort(key=lambda x: x.get("code") not in top)
        out += [_t("practice", "choice", x) for x in pool[:8]]
        if done:
            out.append(_t("apply", "write", rng.choice(done)["write"], repeat=True))
    return out


def easier_tasks(lesson: dict, rng, n=3) -> list[dict]:
    """Zusatzaufgaben, wenn die Trefferquote beim Üben unter 70 % liegt."""
    items = list(lesson.get("choice", []))
    rng.shuffle(items)
    return [_t("practice", "choice", x, info="Noch etwas Festigung, bevor es weitergeht.") for x in items[:n]]
