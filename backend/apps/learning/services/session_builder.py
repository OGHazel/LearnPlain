"""Baut die Aufgaben einer Tagessitzung aus dem Plan (Vorbild: startSession im Prototyp).

Kapitel: warm (fällige Wiederholungen) · neu (Wörter, Erklärung, Beobachten, Verstehen) ·
practice (Tippen, Satzbau, Gemischtes mit Altem, Wörter) · apply (Lesen, Schreiben) · check.
"""

import math
import random
import re

from apps.content.services import catalog

from ..models import LessonState
from . import clock, reviews, tasks, vocab
from .garden import DAILY_WORDS, MAX_RULE_CARDS, WORD_ROUND, due_words

NEW_WORDS = 8
ACCENT = re.compile("[áéíóú]")
SPOKEN = 2  # davon laut gesagt, wenn das Mikrofon an ist


def shuffled(q: dict, options="o", right="a") -> dict:
    """Frage mit gemischten Antworten, die Lösung zieht mit. In den Quelldaten steht sie meist vorn."""
    order = list(range(len(q[options])))
    random.Random(f"{clock.today()}:{q.get('s') or q.get('q')}:{q[options]}").shuffle(order)
    return {**q, options: [q[options][k] for k in order], right: order.index(q[right])}


def _t(ch, typ, item, **kw):
    if typ == "choice":
        item = shuffled(item)
        if item.get("r"):  # Begründungen
            item = shuffled(item, "r", "ra")
    elif typ == "read":
        item = {**item, "q": [shuffled(q) for q in item["q"]]}
    elif typ == "notice":
        item = {**item, "q": shuffled(item["q"])}
    return {"ch": ch, "type": typ, "item": item, **kw}


def practice_task(typ: str, item: dict) -> dict:
    return _t("practice", typ, item)


def done_lessons(user) -> list[dict]:
    ids = set(LessonState.objects.filter(user=user).values_list("lesson_id", flat=True))
    return [L for L in catalog.lessons() if L["id"] in ids]


def due_rules(user) -> list:
    return list(reviews.due_until(user, clock.day_offset(1)).filter(item_kind="rule").order_by("due")[:MAX_RULE_CARDS])


def _card(card: str, reps: int) -> dict | None:
    """Regelkarte als Aufgabe; hat sie Varianten, kommt jedes Mal ein anderer Satz zur gleichen Regel."""
    it = tasks.card_item(card)
    if it and it.get("vars"):
        p, a = it["vars"][reps % len(it["vars"])]
        it = {**{k: v for k, v in it.items() if k != "vars"}, "p": p, "a": [a], "accent": a}
    return it


def _word_card(st) -> dict | None:
    w = vocab.task_item(st.item_id)
    return _t("warm", "vflip" if st.skill == reviews.RECOGNIZE else "vtype", w, review=True) if w else None


def warm_tasks(user, rng, words: int = DAILY_WORDS) -> list[dict]:
    """Aufwärmen: fällige Regelkarten und höchstens `words` Wörter (der Rest wartet im Wörterbuch)."""
    out = []
    for st in due_rules(user):
        it = _card(st.item_id, st.reps)
        if it:
            out.append(_t("warm", "review", it, lk=st.item_id.split(":")[0]))
    out += [t for st in due_words(user, words) if (t := _word_card(st))]
    syn = vocab.syn_candidates(user)
    if syn:
        out.append(_t("warm", "vsyn", vocab.syn_item(rng.choice(syn))))
    rng.shuffle(out)
    return out


def word_round(user, rng) -> list[dict]:
    """Übungsrunde aus dem Wörterbuch: die nächsten fälligen Wörter."""
    out = [t for st in due_words(user, WORD_ROUND) if (t := _word_card(st))]
    rng.shuffle(out)
    return out


def old_items(user, lesson: dict, rng) -> list[tuple[str, dict, str | None]]:
    """Material aus früheren Lektionen für die gemischte Phase, häufige Fehlercodes zuerst."""
    top = vocab.top_codes(user)
    items = []
    for L in done_lessons(user):
        if L["seq"] >= lesson["seq"]:
            continue
        items += [
            ("choice", x, L["id"]) for x in L.get("mixed", []) + [c for c in L.get("choice", []) if len(c["o"]) <= 3]
        ]
        items += [("type", x, L["id"]) for x in L.get("type", [])]
    rng.shuffle(items)
    items.sort(key=lambda x: x[1].get("code") not in top)
    return items


def mixed(user, lesson, rng) -> list[dict]:
    cur: list[tuple[str, dict, str | None]] = [("choice", x, None) for x in lesson.get("mixed", [])]
    rng.shuffle(cur)
    old = old_items(user, lesson, rng)[: max(2, math.ceil(len(cur) * 0.8))]
    out: list[tuple[str, dict, str | None]] = []
    while cur or old:
        if cur:
            out.append(cur.pop(0))
        if old:
            out.append(old.pop(0))
    return [_t("practice", typ, it, **({"lk": lk} if lk else {})) for typ, it, lk in out]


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


INTRO_AT_ONCE = 5  # so viele neue Wörter zeigt eine Einführung höchstens


def learn_tasks(user, ids: list[str], rng) -> list[dict]:
    """Selbst ausgesuchte Wörter lernen: in kleinen Gruppen kennenlernen, dann alle eintippen."""
    neu: list[dict] = []
    practice: list[dict] = []
    for k in range(0, len(ids), INTRO_AT_ONCE):
        n, p = word_tasks(user, ids[k : k + INTRO_AT_ONCE], rng)
        neu += n
        practice += p
    rng.shuffle(practice)
    return neu + practice


def _parrot_pool(user, lesson: dict | None) -> list[dict]:
    """Nachsprech-Sätze: aus der heutigen Lektion, sonst aus gelernten; Sätze mit schwachen Lauten zuerst."""
    sources = [lesson] if lesson and lesson.get("parrot") else done_lessons(user)
    out = []
    for L in sources:
        for line in L.get("parrot", []):
            es, de = (x.strip() for x in line.split("|"))
            out.append({"es": es, "de": de, "lk": L["id"]})
    return out


def _weak_sounds(user) -> list[str]:
    from .insights import sound_sites

    return [x["id"] for x in sound_sites(user)]


def speaking_tasks(user, lesson: dict | None, rng, speak: bool) -> tuple[list[dict], list[dict]]:
    """Etwa 15 % Sprechen (Vorbild: addSpeaking im Prototyp): zwei Wörter laut im Aufwärmen, Papagei und
    Minimalpaar beim Üben. Ohne Mikrofon: ein Diktat statt des Papageis, sonst nichts."""
    pool = _parrot_pool(user, lesson)
    rng.shuffle(pool)
    if not speak:
        return [], [_t("practice", "dict", {"es": p["es"], "de": p["de"]}) for p in pool[:1]]
    practice = [_t("practice", "parrot", {"es": p["es"], "de": p["de"]}) for p in pool[:1]]
    pairs = list(catalog.speech().get("pairs", []))
    rng.shuffle(pairs)
    weak = _weak_sounds(user)
    pairs.sort(key=lambda p: p["s"] not in weak)
    for p in pairs[:1]:
        practice.append(_t("practice", "pair", {**p, "target": rng.choice(["a", "b"])}))
    # zwei Wörter laut statt getippt: die nächsten fälligen nach denen des Aufwärmens, sonst irgendwelche bekannten
    due = [st.item_id for st in due_words(user, DAILY_WORDS)]
    known = sorted(vocab.known_ids(user) - set(due))
    rng.shuffle(known)
    say = (due[DAILY_WORDS - SPOKEN :] + known)[:SPOKEN]
    # review: war fällig und fällt weg, wenn es beim Fortsetzen schon anderswo geübt ist
    warm = [_t("warm", "vsay", w, review=w["id"] in due) for w in (vocab.task_item(i) for i in say) if w]
    return warm, practice


def build(user, plan: dict, speak: bool = False) -> list[dict]:
    rng = random.Random(f"{user.id}:{clock.today()}:{plan['kind']}")
    kind = plan["kind"]
    spoken = SPOKEN if speak and kind in ("lesson", "consolidate", "review") else 0
    out = warm_tasks(user, rng, DAILY_WORDS - spoken) if "warm" in plan["chapters"] else []
    lesson = (
        (catalog.check if kind == "check" else catalog.lesson)(plan["lesson"]["id"]) if plan.get("lesson") else None
    )
    lid = lesson["id"] if lesson else ""
    if lesson is None and kind in ("lesson", "consolidate", "entry", "check"):
        raise LookupError(f"Für „{kind}“ fehlt die Lektion im Plan")

    if kind == "lesson" and lesson:
        words = vocab.pending_words(user, lesson, catalog.lessons())[:NEW_WORDS]
        w_neu, w_practice = word_tasks(user, words, rng)
        out += w_neu
        out.append(
            _t("neu", "theory", {"title": lesson["title"], "blocks": lesson["theory"], "merk": lesson.get("merk")})
        )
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
    elif kind == "consolidate" and lesson:
        words = vocab.pending_words(user, lesson, catalog.lessons())[:4]
        w_neu, w_practice = word_tasks(user, words, rng, intro=False)
        out += w_neu
        types = [_t("practice", "type", x, ref=f"{lid}:type:{i}") for i, x in enumerate(lesson.get("type", []))]
        rng.shuffle(types)
        out += types + mixed(user, lesson, rng) + w_practice
        out.append(_t("apply", "write", lesson["write"], repeat=True))
    elif kind == "entry" and lesson:
        out += entry_tasks(lesson, rng)
    elif kind == "check" and lesson:
        ch = [_t("check", "choice", x, test=True) for x in lesson["choice"]]
        ty = [_t("check", "type", x, test=True) for x in lesson["type"]]
        rng.shuffle(ch)
        rng.shuffle(ty)
        out += ch + ty + [_t("check", "write", lesson["write"])]
    else:
        done = done_lessons(user)
        pool = [
            (x, L["id"])
            for L in done
            for x in L.get("mixed", []) + [c for c in L.get("choice", []) if len(c["o"]) <= 3]
        ]
        top = vocab.top_codes(user)
        rng.shuffle(pool)
        pool.sort(key=lambda x: x[0].get("code") not in top)
        out += [_t("practice", "choice", x, lk=lid) for x, lid in pool[:8]]
        if done:
            out.append(_t("apply", "write", rng.choice(done)["write"], repeat=True))
    if kind in ("lesson", "consolidate", "review"):
        warm, practice = speaking_tasks(user, lesson if kind == "lesson" else None, rng, speak)
        out = _insert_after(out, "warm", warm)
        out = _insert_after(out, "practice", practice)
    return out


def _insert_after(out: list[dict], ch: str, extra: list[dict]) -> list[dict]:
    """Aufgaben ans Ende eines Kapitels hängen (oder an den Anfang, wenn es das Kapitel noch nicht gibt)."""
    if not extra:
        return out
    last = max((k for k, t in enumerate(out) if t["ch"] == ch), default=None)
    if last is None:
        order = ["warm", "neu", "practice", "apply", "check"]
        last = max((k for k, t in enumerate(out) if order.index(t["ch"]) < order.index(ch)), default=-1)
    return out[: last + 1] + extra + out[last + 1 :]


WARM_IN_SCENARIO = 6
PREP_NEW = 8
PREP_PRACTICE = 6


def scenario_tasks(user, sc: dict, unit: int, rng) -> list[dict]:
    """Eine Einheit eines Szenarios als Sitzung, vorne bis zu 6 fällige Wiederholungen."""
    out = warm_tasks(user, rng)[:WARM_IN_SCENARIO]
    u = sc["units"][unit]
    if u["kind"] == "words":
        known = vocab.known_ids(user)
        new = [w for w in u.get("words", []) if w not in known]
        w_neu, w_practice = word_tasks(user, new, rng)
        out += w_neu + w_practice
        if not new:  # alles schon bekannt: nur abrufen
            out += [_t("practice", "vtype", w) for w in (vocab.task_item(i) for i in u.get("words", [])) if w]
    elif u["kind"] == "practice":
        out += [_t("practice", "choice", x) for x in u.get("choice", [])]
        out += [_t("practice", "type", x) for x in u.get("type", [])]
        out += [_t("practice", "order", x) for x in u.get("order", [])]
    elif u["kind"] == "read":
        out.append(_t("apply", "read", u["item"]))
    else:
        out.append(
            _t(
                "role",
                "role",
                {"steps": u["steps"], "partner": sc.get("partner", ""), "title": u["title"]},
                **({"test": True} if u.get("test") else {}),
            )
        )
    return out


def prep_tasks(user, sc: dict, rng) -> list[dict]:
    """„Erst Wörter üben“: fehlende Wörter einführen, schon gesehene noch einmal abrufen."""
    from .scenarios import word_state, words_of

    states = word_state(user, words_of(sc))
    miss = [w for w, v in states.items() if v == "miss"][:PREP_NEW]
    prac = [w for w, v in states.items() if v == "prac"][:PREP_PRACTICE]
    w_neu, w_practice = word_tasks(user, miss, rng)
    again = [_t("practice", "vtype", w) for w in (vocab.task_item(i) for i in prac) if w]
    return w_neu + w_practice + again


RULE_EXTRA = 5  # Aufgaben der Lektion zusätzlich zu ihren Regelkarten


def rule_tasks(user, lesson: dict, rng) -> list[dict]:
    """Spickzettel üben: alle Regelkarten der Lektion, dazu ein paar ihrer Aufgaben."""
    reps = dict(reviews.rule_states(user, lesson).values_list("item_id", "reps"))
    cards = [_t("warm", "review", it) for i in reviews.rule_ids(lesson) if (it := _card(i, reps.get(i, 0)))]
    more = [("choice", x) for x in lesson.get("choice", []) + lesson.get("mixed", [])]
    more += [("type", x) for x in lesson.get("type", [])]
    rng.shuffle(cards)
    rng.shuffle(more)
    return cards + [_t("practice", typ, x) for typ, x in more[:RULE_EXTRA]]


REPAIR_TASKS = 10  # etwa 5 Minuten


REPAIR_MIN = 3  # mit weniger Aufgaben lohnt keine Reparatur


def repair_tasks(user, code: str, rng) -> list[dict]:
    """Baustelle reparieren: Aufgaben mit diesem Fehlercode aus gelernten oder erkannten Lektionen. Reichen sie nicht,
    füllen Regelkarten auf, bei Wortschatz und Akzenten eigene Wörter."""
    pool: list[tuple[str, dict, str | None]] = []
    done = done_lessons(user)
    for L in done:
        pool += [("choice", x, L["id"]) for x in L.get("choice", []) + L.get("mixed", []) if x.get("code") == code]
        pool += [("type", x, L["id"]) for x in L.get("type", []) if x.get("code") == code]
    rng.shuffle(pool)
    more: list[tuple[str, dict, str | None]] = []
    if len(pool) < REPAIR_TASKS:
        for L in done:
            for n, x in enumerate(L.get("srs", [])):
                if x["code"] == code and (it := _card(f"{L['id']}:{n}", rng.randrange(4))):
                    more.append(("review", it, L["id"]))
        if code in ("LEX", "ORT"):
            own = [w for i in sorted(vocab.known_ids(user)) if (w := vocab.task_item(i))]
            more += [("vtype", w, None) for w in own if code == "LEX" or ACCENT.search(w["es"])]
        rng.shuffle(more)
    info = f"Baustelle: {tasks.CODES.get(code, code)}"
    return [
        _t("practice", typ, x, info=info, **({"lk": lid} if lid else {}))
        for typ, x, lid in (pool + more)[:REPAIR_TASKS]
    ]


def can_repair(user, code: str) -> bool:
    return len(repair_tasks(user, code, random.Random(0))) >= REPAIR_MIN


ENTRY_TASKS = 5


def entry_tasks(lesson: dict, rng) -> list[dict]:
    """Einstiegs-Check: 5 Prüfaufgaben aus der Lektion, Auswahl und Tippen gemischt, ohne Hilfen."""
    ch = list(lesson.get("choice", [])) + list(lesson.get("mixed", []))
    ty = list(lesson.get("type", []))
    rng.shuffle(ch)
    rng.shuffle(ty)
    picked = [("type", x) for x in ty[:2]]
    picked += [("choice", x) for x in ch[: ENTRY_TASKS - len(picked)]]
    rng.shuffle(picked)
    return [_t("check", typ, x, test=True) for typ, x in picked]


FOLLOWUP_TASKS = 5


def followup_tasks(lesson: dict, code: str | None, ch: str, rng, skip=None) -> list[dict]:
    """Nachschub nach einem Fehler in der Wiederholung: Prüfaufgaben derselben Lektion, gleicher
    Fehlercode zuerst, ohne die gerade verpatzte Aufgabe."""
    pool = [("choice", x) for x in lesson.get("choice", []) + lesson.get("mixed", [])]
    pool += [("type", x) for x in lesson.get("type", [])]
    same = (skip or {}).get("s")  # am Satz erkennen: die Antworten der gestellten Aufgabe sind gemischt
    pool = [p for p in pool if not same or p[1].get("s") != same]
    rng.shuffle(pool)
    pool.sort(key=lambda p: p[1].get("code") != code)
    info = f"Noch mal genauer hin: {lesson['title']}"
    return [_t(ch, typ, x, test=True, followup=lesson["id"], info=info) for typ, x in pool[:FOLLOWUP_TASKS]]


def easier_tasks(lesson: dict, rng, n=3) -> list[dict]:
    """Zusatzaufgaben, wenn die Trefferquote beim Üben unter 70 % liegt."""
    items = list(lesson.get("choice", []))
    rng.shuffle(items)
    return [_t("practice", "choice", x, info="Noch etwas Festigung, bevor es weitergeht.") for x in items[:n]]
