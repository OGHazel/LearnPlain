"""Baut eine Spielrunde aus dem vorberechneten Pool eines Spiels.

Stufen: 1 = nur neue Wörter des Clusters, 2 = 70 % neu + 30 % Wiederholung,
3 = Boss (Fallen, alles Bekannte). Fällige Wiederholungen werden bevorzugt eingemischt.
"""

import random
import re

from django.conf import settings

from apps.content.services import audio, catalog
from apps.learning.services.reviews import due_ids

ITEM_KIND = {"artikel_swipe": "word", "ff_falle": "word", "satzpuzzle": "sentence"}
DEFAULT_COUNT = {"artikel_swipe": 20, "ff_falle": 12, "satzpuzzle": 8}
PUNCT = re.compile(r"^[¿¡\"“(]+|[.,;:!?\"”)…]+$")


def pick(slot, tier: int, user, count: int, rng: random.Random) -> list[str]:
    pool = slot["pool"]
    own = list(pool.get("1", []))
    allp = list(pool.get("2", own))
    if tier == 3:
        base = list(pool.get("3", allp))
        if len(base) < count:
            base += [x for x in allp if x not in base]
        cand = base
    elif tier == 2:
        n_old = round(count * 0.3)
        old = [x for x in allp if x not in set(own)]
        due = [x for x in due_ids(user, ITEM_KIND.get(slot["game"], "word"), candidates=old, limit=n_old)]
        rest_old = [x for x in old if x not in due]
        chosen = due + rng.sample(rest_old, max(0, min(len(rest_old), n_old - len(due))))
        chosen += rng.sample(own, min(len(own), count - len(chosen)))
        rng.shuffle(chosen)
        return chosen[:count]
    else:
        cand = own or allp
        if slot["game"] == "satzpuzzle":  # eigene Puzzles vor kurzen Beispielsätzen
            own_p = [x for x in cand if x.startswith(f"{slot['cluster_id']}-P")]
            if len(own_p) >= 5:
                cand = own_p
    if tier == 3:  # Fallen zuerst, dann auffüllen
        traps = [x for x in pool.get("3", []) if x in cand]
        rest = [x for x in cand if x not in set(traps)]
        rng.shuffle(traps)
        rng.shuffle(rest)
        return (traps + rest)[:count]
    return rng.sample(cand, min(len(cand), count))


def article_item(w):
    m = re.match(r"^(el|la|los|las) (.+)$", w["es"])
    if not m or w["gender"] not in ("m", "f"):
        return None
    return {
        "id": w["id"],
        "word": m.group(2),
        "article": "el" if w["gender"] == "m" else "la",
        "de": w["de"][0] if w["de"] else "",
        "emoji": w["emoji"],
    }


FF_FALSE = re.compile(r"Nicht (?:nur )?„([^“]+)“")


def ff_item(w, all_words, rng):
    truth = w["de"][0] if w["de"] else ""
    m = FF_FALSE.search(w["ff"])
    wrong = m.group(1) if m else None
    if not wrong:  # Fallback: Bedeutung eines anderen False Friends
        others = [x for x in all_words if x["ff"] and x["id"] != w["id"] and x["de"] and x["wt"] == w["wt"]]
        wrong = rng.choice(others)["de"][0] if others else None
    correct = wrong is None or rng.random() < 0.5
    return {
        "id": w["id"],
        "es": w["es"],
        "claim": truth if correct else wrong,
        "correct": correct,
        "truth": truth,
        "explain": w["ff"],
    }


def tiles_of(sentence: str):
    toks = [PUNCT.sub("", t) for t in sentence.split()]
    toks = [t for t in toks if t]
    if toks and not toks[0].isupper() and len(toks[0]) > 1:
        toks[0] = toks[0][0].lower() + toks[0][1:]
    return toks


def puzzle_item(item_id, slot, words, puzzles, rng, n_traps):
    if item_id in puzzles:
        p = puzzles[item_id]
        es, de, traps = p["es"], p["de"], list(p["traps"])
    elif item_id in words and words[item_id]["ex_es"]:
        w = words[item_id]
        es, de, traps = w["ex_es"], w["ex_de"], []
    else:
        return None  # Textsätze haben (noch) keine Einzelübersetzung
    sol = tiles_of(es)
    lower = {t.lower() for t in sol}
    if not traps:
        traps = [t for t in slot["extra"].get("traps", []) if t.lower() not in lower]
    traps = traps[:n_traps]
    tiles = sol + traps
    rng.shuffle(tiles)
    end = es.strip()[-1] if es.strip()[-1] in ".?!" else ""
    return {"id": item_id, "de": de, "tiles": tiles, "solution": sol, "end": end, "es": es}


def is_playable(game: str) -> bool:
    return game in settings.PLAYABLE_GAMES


def build(slot: dict, tier: int, user, seed=None) -> list[dict]:
    rng = random.Random(seed)
    game = slot["game"]
    count = slot["params"].get("items") or DEFAULT_COUNT.get(game, 10)
    words, puzzles = catalog.words(), catalog.puzzles()
    ids = pick(slot, tier, user, count * 2, rng)  # doppelt ziehen, weil manche Einträge herausfallen
    items = []
    for i in ids:
        if game == "artikel_swipe":
            it = article_item(words[i]) if i in words else None
        elif game == "ff_falle":
            it = ff_item(words[i], list(words.values()), rng) if i in words else None
        elif game == "satzpuzzle":
            it = puzzle_item(i, slot, words, puzzles, rng, slot["params"].get("traps", 0) if tier < 3 else 2)
        else:
            it = {"id": i}
        if it:
            if game in ("artikel_swipe", "ff_falle"):
                it["audio"] = audio.url("word", i)
            elif game == "satzpuzzle":
                it["audio"] = audio.url("puzzle" if i in puzzles else "example", i)
            items.append(it)
        if len(items) >= count:
            break
    return items
