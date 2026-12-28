"""Lernstapel üben: Karten zu beliebigen Themen, mit demselben Wachstum wie Wörter, aber getrennt gezählt."""

import re

from apps.content.services import catalog

from ..models import ReviewState
from . import clock, garden, grading

KIND = "card"
ROUND = 20  # Karten je Runde
NEW_CARDS = 10  # davon höchstens neue


def label(deck_id: str) -> dict:
    d = catalog.decks().get(deck_id)
    return {"id": deck_id, "title": d["title"] if d else deck_id}


def _states(user) -> dict[str, ReviewState]:
    """Lernstände zu Karten, die es (noch) gibt."""
    existing = {cid for d in catalog.decks().values() for cid in d["cards"]}
    rows = ReviewState.objects.filter(user=user, item_kind=KIND)
    return {st.item_id: st for st in rows if st.item_id in existing}


def _due(states, cards) -> list[ReviewState]:
    end = clock.day_offset(1)
    return sorted((st for i, st in states.items() if i in cards and st.due < end), key=garden.urgency)


def count_due(user) -> int:
    states = _states(user)
    return len(_due(states, states))


def counts(user, deck_id: str) -> dict:
    """left: heute noch fällig, new: noch nie gesehen (ein Angebot, kein Rückstand)."""
    cards = catalog.decks().get(deck_id, {"cards": {}})["cards"]
    states = _states(user)
    return {"left": len(_due(states, cards)), "new": sum(i not in states for i in cards)}


def overview(user) -> dict:
    states = _states(user)
    out = []
    for d in catalog.decks().values():
        mine = [states[i] for i in d["cards"] if i in states]
        out.append(
            {
                **{k: d[k] for k in ("id", "title", "license", "authors")},
                "total": len(d["cards"]),
                "new": len(d["cards"]) - len(mine),
                "due": len(_due(states, d["cards"])),
                "stages": garden.count_stages(st.interval for st in mine),
            }
        )
    return {"decks": out, "problems": catalog.import_problems() if user.is_staff else []}


def round_items(user, deck_id: str, rng) -> list[tuple[str, dict]]:
    """[(Aufgabentyp, Karte)]: erst Fälliges, dann neue Karten in der Reihenfolge des Stapels."""
    cards = catalog.decks()[deck_id]["cards"]
    states = _states(user)
    ids = [st.item_id for st in _due(states, cards)][:ROUND]
    ids += [i for i in cards if i not in states][: min(NEW_CARDS, ROUND - len(ids))]
    out = [_task(cards[i], rng) for i in ids]
    rng.shuffle(out)
    return out


def _task(card: dict, rng) -> tuple[str, dict]:
    item = {k: card[k] for k in ("id", "q", "a", "why", "source")}
    if card["type"] != "choice":
        return card["type"], item
    options = [card["a"][0], *card["wrong"]]
    rng.shuffle(options)
    return "pick", {**item, "o": options, "a": options.index(card["a"][0])}


def check_cloze(raw: str, accepted: list[str]) -> dict:
    """Groß und klein ist egal. near: fast richtig, nur bei längeren Wörtern und nie bei Zahlen."""
    v = grading.norm(raw)
    targets = [grading.norm(a) for a in accepted]
    if v in targets:
        return {"ok": True, "near": False}
    near = any(
        len(t) >= 5
        and re.findall(r"\d+", t) == re.findall(r"\d+", v)
        and grading.levenshtein(v[:200], t[:200]) <= (2 if len(t) >= 10 else 1)
        and len(t) <= 200
        for t in targets
    )
    return {"ok": False, "near": near}
