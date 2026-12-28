"""Wörter im Vokabelheft: getrennt geplant für Erkennen und Selbst-Sagen."""

import re
from collections import Counter
from datetime import timedelta

from apps.content.services import audio, catalog

from ..models import ErrorLog, ReviewState
from . import clock, reviews


def task_item(wid: str) -> dict | None:
    """Wort als Aufgabe: Deutsch -> Spanisch tippen bzw. Spanisch -> Deutsch umdrehen."""
    w = catalog.words().get(wid)
    if not w:
        return None
    return {
        "id": wid,
        "es": w["es"],
        "de": w["de"],
        "wt": w["wt"],
        "emoji": w["emoji"],
        "a": [w["es"], *_without_article(w)],
        "accent": w["es"],
        "alt": catalog.same_meaning(wid),
    }


def _without_article(w: dict) -> list[str]:
    """„lunes“ statt „el lunes“ reicht, wenn auch das Deutsche keinen Artikel hat (Montag)."""
    bare = catalog.ARTICLE.sub("", w["es"])
    return [bare] if w["wt"] == "N" and bare != w["es"] and not re.match(r"(der|die|das) ", w["de"][0]) else []


def intro_item(wid: str) -> dict:
    w = catalog.words()[wid]
    return {
        "id": wid,
        "es": w["es"],
        "de": w["de"],
        "wt": w["wt"],
        "emoji": w["emoji"],
        "mn": w["mn"],
        "ex": [w["ex_es"], w["ex_de"]],
        "audio": audio.url("word", wid),
    }


def mc_item(wid: str, pool: list[str], rng) -> dict:
    """Spanisches Wort, drei deutsche Bedeutungen zur Auswahl."""
    words = catalog.words()
    w = words[wid]
    right = w["de"][0]
    # Ablenker zuerst aus den Wörtern derselben Sitzung (gleiche Wortart), sonst aus demselben Cluster
    same = [words[i]["de"][0] for i in pool if i != wid and i in words and words[i]["wt"] == w["wt"]]
    rest = [
        x["de"][0]
        for x in words.values()
        if x["cluster_id"] == w["cluster_id"] and x["wt"] == w["wt"] and x["kind"] == "core"
    ]
    distract = [d for d in dict.fromkeys(same) if d not in w["de"]]
    distract = rng.sample(distract, min(2, len(distract)))
    if len(distract) < 2:
        more = [d for d in dict.fromkeys(rest) if d not in w["de"] and d not in distract]
        distract += rng.sample(more, min(2 - len(distract), len(more)))
    opts = [right] + distract
    rng.shuffle(opts)
    return {"id": wid, "es": w["es"], "emoji": w["emoji"], "o": opts, "a": opts.index(right)}


SYN_MIN_REPS = 2  # Synonym erst, wenn das Wort selbst schon zweimal sicher gesagt wurde


def syn_item(wid: str) -> dict | None:
    """Anderes Wort für ein gut bekanntes Wort (z. B. el zumo -> el jugo)."""
    w = catalog.words().get(wid)
    syn = w.get("extra", {}).get("syn") if w else None
    if not w or not syn:
        return None
    clean = re.sub(r"\s*\(.*?\)", "", syn).strip()
    return {"id": wid, "es": w["es"], "de": w["de"], "a": [clean], "accent": clean, "note": syn}


def syn_candidates(user) -> list[str]:
    words = catalog.words()
    ids = ReviewState.objects.filter(
        user=user, item_kind="word", skill=reviews.PRODUCE, reps__gte=SYN_MIN_REPS
    ).values_list("item_id", flat=True)
    return sorted(i for i in ids if words.get(i, {}).get("extra", {}).get("syn"))


def states(user, ids=None) -> dict[str, dict]:
    """Gedächtnisstand je Wort und Fähigkeit: {Wort-ID: {recognize: …, produce: …}}."""
    qs = ReviewState.objects.filter(user=user, item_kind="word").order_by("item_id")
    if ids is not None:
        qs = qs.filter(item_id__in=ids)
    per: dict[str, dict] = {}
    for st in qs:
        per.setdefault(st.item_id, {})[st.skill] = {
            "interval": st.interval,
            "reps": st.reps,
            "due": clock.local_date(st.due).isoformat(),
        }
    return per


def _entry(w: dict, skills: dict) -> dict:
    """Wort mit Gedächtnisstand, wie es Vokabelheft und Stöbern zeigen."""
    return {
        **{k: w[k] for k in ("id", "es", "de", "wt", "emoji")},
        "recognize": skills.get(reviews.RECOGNIZE),
        "produce": skills.get(reviews.PRODUCE),
    }


def notebook(user, wt: str | None = None, q: str | None = None) -> list[dict]:
    """Eigene Wörter mit Gedächtnisstand je Fähigkeit (Erkennen, Sagen)."""
    words = catalog.words()
    per = states(user)
    allowed = set(catalog.search(q, limit=500)) if q else None
    out = []
    for wid, skills in per.items():
        w = words.get(wid)
        if not w or (wt and w["wt"] != wt) or (allowed is not None and wid not in allowed):
            continue
        out.append(_entry(w, skills))
    return sorted(out, key=lambda x: x["es"].split(" ")[-1])


PAGE = 50  # Wörter je Seite beim Stöbern


def discover(user, *, level="", cluster="", wt="", q="", new=False, offset=0) -> dict:
    """Alle Wörter des Kurses zum Stöbern, in Kursreihenfolge; Suche auch nach Formen und deutscher Bedeutung."""
    words = catalog.words()
    levels = {c["id"]: c["level"] for c in catalog.clusters()}
    seq = {cid: n for n, cid in enumerate(levels)}
    found = set(catalog.search(q, limit=500)) if q else None
    known = known_ids(user) if new else set()
    needle = q.strip().lower()

    def fits(w: dict) -> bool:
        return (
            (not level or levels.get(w["cluster_id"]) == level)
            and (not cluster or w["cluster_id"] == cluster)
            and (not wt or w["wt"] == wt)
            and w["id"] not in known
            and (found is None or w["id"] in found or any(needle in de.lower() for de in w["de"]))
        )

    hits = sorted((w for w in words.values() if fits(w)), key=lambda w: (seq.get(w["cluster_id"], 99), w["order"]))
    page = hits[offset : offset + PAGE]
    per = states(user, [w["id"] for w in page])
    return {
        "total": len(hits),
        "page": PAGE,
        "items": [{**_entry(w, per.get(w["id"], {})), "cluster": w["cluster_id"]} for w in page],
    }


def top_codes(user, days: int = 14, n: int = 2) -> list[str]:
    since = clock.today() - timedelta(days=days)
    c = Counter(ErrorLog.objects.filter(user=user, day__gt=since).values_list("code", flat=True))
    return [code for code, _ in c.most_common(n)]


def known_ids(user) -> set[str]:
    return set(ReviewState.objects.filter(user=user, item_kind="word").values_list("item_id", flat=True))


def pending_words(user, lesson: dict, lessons: list[dict]) -> list[str]:
    """Wörter, die für diese Lektion noch eingeführt werden müssen: zuerst die eigenen,
    dann liegengebliebene aus früheren Lektionen."""
    known = known_ids(user)
    own = [w for w in lesson.get("words", []) if w not in known]
    older = [w for L in lessons if L["seq"] < lesson["seq"] for w in L.get("words", []) if w not in known]
    return list(dict.fromkeys(own + older))


def add_words(user, ids) -> int:
    """Neue Wörter anlegen, versetzt fällig wie im Prototyp: Sagen ab morgen, Erkennen ab übermorgen
    (jedes zweite Wort einen Tag später). Gibt die Zahl der wirklich neuen Wörter zurück."""
    n = 0
    for k, wid in enumerate(ids):
        n += reviews.add_new(user, "word", wid, reviews.PRODUCE, clock.day_offset(1 + k % 2))
        reviews.add_new(user, "word", wid, reviews.RECOGNIZE, clock.day_offset(2 + k % 2))
    return n
