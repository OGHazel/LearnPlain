"""Szenarien für Lernende: Liste mit Fortschritt und Wort-Bereitschaft, Fortschritt nach einer Einheit.

Bereitschaft wie im Prototyp: ein Wort „fehlt“ ohne Karte, ist „zu üben“, solange eine seiner Karten
(Erkennen oder Sagen) ein Intervall unter READY_DAYS hat, und „sitzt“ ab READY_DAYS.
"""

from apps.content.services import catalog

from ..models import ReviewState, ScenarioState
from . import clock

READY_DAYS = 3
LEVELS = ["A1", "A2", "B1", "B2", "C1"]


def words_of(sc: dict) -> list[str]:
    return [w for u in sc["units"] if u["kind"] == "words" for w in u.get("words", [])]


def word_state(user, ids: list[str]) -> dict[str, str]:
    worst: dict[str, float] = {}
    for wid, interval in ReviewState.objects.filter(user=user, item_kind="word", item_id__in=ids).values_list(
        "item_id", "interval"
    ):
        worst[wid] = min(interval, worst.get(wid, interval))
    return {w: ("miss" if w not in worst else "ok" if worst[w] >= READY_DAYS else "prac") for w in ids}


def readiness(user, sc: dict) -> dict:
    states = word_state(user, words_of(sc))
    out = {"ok": 0, "prac": 0, "miss": 0, "total": len(states)}
    for v in states.values():
        out[v] += 1
    return out


def _states(user) -> dict[str, ScenarioState]:
    return {st.scenario_id: st for st in ScenarioState.objects.filter(user=user)}


def _summary(sc: dict, st: ScenarioState | None, words: dict) -> dict:
    return {
        "id": sc["id"],
        "title": sc["title"],
        "emoji": sc.get("emoji", ""),
        "level": sc["level"],
        "cluster": sc["cluster"],
        "can": sc.get("can", ""),
        "units": [u["title"] for u in sc["units"]],
        "unit": st.unit if st else 0,
        "done": bool(st and st.done_on),
        "words": words,
    }


def list_for(user) -> list[dict]:
    states = _states(user)
    scs = sorted(catalog.scenarios(), key=lambda x: (LEVELS.index(x["level"]) if x["level"] in LEVELS else 9, x["seq"]))
    all_ids = [w for sc in scs for w in words_of(sc)]
    ws = word_state(user, all_ids)
    out = []
    for sc in scs:
        counts = {"ok": 0, "prac": 0, "miss": 0, "total": 0}
        for w in words_of(sc):
            counts[ws[w]] += 1
            counts["total"] += 1
        out.append(_summary(sc, states.get(sc["id"]), counts))
    return out


def detail(user, sid: str) -> dict | None:
    sc = catalog.scenario(sid)
    if not sc:
        return None
    states = word_state(user, words_of(sc))
    words = catalog.words()
    missing = [
        {"id": w, "es": words[w]["es"], "de": words[w]["de"]} for w, v in states.items() if v == "miss" and w in words
    ]
    return {**_summary(sc, _states(user).get(sid), readiness(user, sc)), "missing": missing}


def current(user) -> dict | None:
    """Zuletzt bearbeitetes, noch nicht fertiges Szenario (für „Heute“)."""
    st = ScenarioState.objects.filter(user=user, done_on__isnull=True, unit__gt=0).order_by("-updated").first()
    sc = catalog.scenario(st.scenario_id) if st else None
    if not sc:
        return None
    return {
        "id": sc["id"],
        "title": sc["title"],
        "emoji": sc.get("emoji", ""),
        "unit": st.unit,
        "units": len(sc["units"]),
        "next": sc["units"][st.unit]["title"],
    }


def unit_to_play(user, sc: dict) -> int:
    """Nächste Einheit; ein durchgespieltes Szenario beginnt wieder bei 0."""
    st = ScenarioState.objects.filter(user=user, scenario_id=sc["id"]).first()
    if not st or st.unit >= len(sc["units"]):
        return 0
    return st.unit


def advance(user, sc: dict, unit: int) -> dict:
    """Nach einer abgeschlossenen Einheit: weiter zur nächsten, am Ende gilt das Szenario als geschafft."""
    st, _ = ScenarioState.objects.select_for_update().get_or_create(user=user, scenario_id=sc["id"])
    n = len(sc["units"])
    if st.unit >= n:
        st.unit = 0
    if unit == st.unit:
        st.unit += 1
    done = st.unit >= n
    if done and not st.done_on:
        st.done_on = clock.today()
    st.save()
    return {"id": sc["id"], "unit": unit, "units": n, "done": done}
