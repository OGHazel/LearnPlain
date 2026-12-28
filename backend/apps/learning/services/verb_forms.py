"""Formen-Trainer: Verbformen je Zeit abfragen. Ein Lernstand gehört zu Verb und Zeit („tener:indef“), nicht zu jeder
einzelnen Person: Wer tuve, tuvo und tuvimos kann, kann das Indefinido von tener."""

import re

from apps.content.services import catalog

from ..models import ReviewState
from . import clock, garden, grading
from .wordcard import COMMAND, PERSONS, TENSES

KIND = "form"
ROUND = 12  # Aufgaben je Runde
VERBS = 6  # verschiedene Verben je Runde
TRAIN = tuple(t for t in TENSES if t[0] != "dat")  # me gusta, te gusta … sind keine Personen des Verbs
TITLES = {key: title for key, title, _, _ in TRAIN}
USE = {key: use for key, _, _, use in TRAIN}
MOOD = {"subj": "subj", "subjimp": "subj", "imp": "imp"}  # alles andere ist Indikativ


def verbs() -> dict[str, dict]:
    """Verben mit Formentabelle in Kursreihenfolge, ohne Wendungen („cómo te llamas“)."""
    return {
        i: w
        for i, w in catalog.words().items()
        if w["wt"] == "V" and " " not in w["es"] and "pres" in (w["extra"].get("table") or {})
    }


def _who(tense: str) -> tuple[str, ...]:
    return COMMAND if tense == "imp" else PERSONS


def _table(wid: str) -> dict[str, list[str]]:
    tab = (catalog.words().get(wid) or {"extra": {}})["extra"].get("table") or {}
    return {key: tab[key] for key, *_ in TRAIN if key in tab}


def _subjects(who: str) -> set[str]:
    """„él, ella, usted“ -> {él, ella, usted}; „nosotros/-as“ -> {nosotros, nosotras}."""
    out = set()
    for w in who.split(", "):
        out.add(w.split("/")[0])
        if w.endswith("/-as"):
            out.add(w.split("/")[0][:-2] + "as")
    return out | ({"tu", "el"} & {grading.strip_accents(x) for x in out})


SPANISH_SUBJECTS = {"tu", *(s for who in PERSONS for s in _subjects(who))}


def check(wid: str, tense: str, person: int, raw: str, exact: str = "") -> dict:
    """Streng, denn hier geht es um die Endung: Ein Tippfehler ist eine falsche Form. Nur ein vergessener Akzent wird
    verziehen, solange dabei keine andere Form desselben Verbs herauskommt (hablo statt habló). exact: die Lösung aus
    der gespeicherten Aufgabe; sie gilt auch, wenn ein neuer Import das Verb entfernt hat."""
    table = _table(wid)
    exact, who = exact or table[tense][person], _who(tense)[person]
    out = {"ok": False, "accent": False, "near": False, "exact": exact, "code": None, "hint": ""}
    v, target = grading.norm(raw), grading.norm(exact)
    first, _, rest = v.partition(" ")
    if rest and first in SPANISH_SUBJECTS:
        if first not in _subjects(who):
            return {**out, "code": "PER", "hint": f"Gefragt war {who}."}
        v = rest
    if tense == "subjimp":  # tuviese ist so richtig wie tuviera
        v = grading.SE_FORM.sub(r"\1ra\2", v)
    if v == target:
        return {**out, "ok": True}

    found = [(t, k) for t, forms in table.items() for k, f in enumerate(forms) if f and grading.norm(f) == v]
    same_letters = _no_accents(v) == _no_accents(target)
    if same_letters and v == _no_accents(v) and not found:
        return {**out, "ok": True, "accent": True}
    if not found:
        return {**out, "code": "ORT" if same_letters else "PER"}
    t, k = next((x for x in found if x[0] == tense), found[0])
    hint = f"„{v}“ ist {_who(t)[k]}" + ("." if t == tense else f", {TITLES[t]}.")
    code = "PER" if t == tense else "TEM" if MOOD.get(t) == MOOD.get(tense) else "MOD"
    return {**out, "code": code, "hint": hint}


def _no_accents(s: str) -> str:
    return re.sub("[áéíóú]", lambda m: "aeiou"["áéíóú".index(m[0])], s)  # ñ und ü bleiben: andere Buchstaben


def _states(user) -> dict[str, ReviewState]:
    """Lernstände zu Verben und Zeiten, die es (noch) gibt."""
    known = verbs()
    out = {}
    for st in ReviewState.objects.filter(user=user, item_kind=KIND):
        wid, _, tense = st.item_id.rpartition(":")
        if wid in known and tense in TITLES:
            out[st.item_id] = st
    return out


def _due(states: dict[str, ReviewState]) -> list[ReviewState]:
    """Fällige, die am dringendsten warten zuerst."""
    end = clock.day_offset(1)
    return sorted((st for st in states.values() if st.due < end), key=garden.urgency)


def count_due(user, tense: str = "") -> int:
    return sum(not tense or st.item_id.endswith(f":{tense}") for st in _due(_states(user)))


def _own(user) -> list[str]:
    mine = set(ReviewState.objects.filter(user=user, item_kind="word").values_list("item_id", flat=True))
    return [i for i in verbs() if i in mine]


def overview(user) -> dict:
    states = _states(user)
    due = [st.item_id.rpartition(":")[2] for st in _due(states)]
    tenses = []
    for key, title, group, use in TRAIN:
        stages = garden.count_stages(st.interval for i, st in states.items() if i.endswith(f":{key}"))
        tenses.append({"key": key, "title": title, "group": group, "use": use, "stages": stages, "due": due.count(key)})
    return {"tenses": tenses, "own": len(_own(user)), "verbs": len(verbs()), "due": len(due)}


def round_items(user, tense: str, scope: str, rng) -> list[dict]:
    """Aufgaben einer Runde. Ohne Zeit: alles Fällige. Mit Zeit: Fälliges, dann neue Verben, dann die schwächsten."""
    states = _states(user)
    allowed = _own(user) if scope == "mine" else list(verbs())
    picks = [st.item_id for st in _due(states) if not tense or st.item_id.endswith(f":{tense}")]
    if tense:
        here = [i for i in (f"{w}:{tense}" for w in allowed if tense in _table(w))]
        new = [i for i in here if i not in states]
        picks += rng.sample(new[: VERBS * 4], min(VERBS, len(new)))  # nah am Kurs, aber nicht immer dieselben
        picks += sorted((i for i in here if i in states), key=lambda i: states[i].interval)
    picks = list(dict.fromkeys(picks))[:VERBS]

    queues = []
    for item_id in picks:
        wid, _, t = item_id.rpartition(":")
        w, forms = catalog.words()[wid], _table(wid).get(t, [])
        persons = [k for k, f in enumerate(forms) if f]
        rng.shuffle(persons)
        base = {"id": item_id, "es": w["es"], "de": w["de"], "emoji": w["emoji"], "tense": TITLES[t], "use": USE[t]}
        queues.append([{**base, "who": _who(t)[k], "person": k, "a": [forms[k]]} for k in persons])
    out: list[dict] = []
    while len(out) < ROUND and any(queues):  # reihum, damit jedes Verb gleich oft vorkommt
        out += [q.pop() for q in queues if q][: ROUND - len(out)]
    rng.shuffle(out)
    return out
