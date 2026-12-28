"""Lesezugriff auf Inhalte mit Prozess-Cache.

Inhalte ändern sich nur beim Import. Nach dem ersten Zugriff liegen sie im Speicher;
der Cache-Schlüssel enthält die Importversion, ein neuer Import macht ihn ungültig.
Rückgabewerte sind einfache Dicts, damit andere Module keine Models brauchen.
"""

import re
import unicodedata
from functools import lru_cache
from typing import Any

from django.conf import settings

from ..models import Cluster, ContentImport, Deck, GameSlot, Lesson, PlacementItem, Puzzle, Scenario, SpeechSet, Word
from .audio import spoken


def version() -> int:
    return ContentImport.objects.order_by("-id").values_list("id", flat=True).first() or 0


def imported_at() -> str | None:
    """Zeitpunkt des letzten Inhaltsimports (ISO), None ohne Inhalte."""
    at = ContentImport.objects.order_by("-id").values_list("created", flat=True).first()
    return at.isoformat() if at else None


def invalidate() -> None:
    _words.cache_clear()
    _by_meaning.cache_clear()
    _puzzles.cache_clear()
    _clusters.cache_clear()
    _lessons.cache_clear()
    _scenarios.cache_clear()
    _speech.cache_clear()
    _forms.cache_clear()
    _forms_plain.cache_clear()
    _decks.cache_clear()


@lru_cache(maxsize=4)
def _words(ver: int) -> dict:
    """Ohne den Zusatz in Klammern („la cocina (cocina)“): Er trennt in den Quelldaten nur gleich geschriebene
    Einträge und ist weder zum Anzeigen noch zum Eintippen gedacht."""
    return {w["id"]: {**w, "es": spoken(w["es"])} for w in Word.objects.values()}


@lru_cache(maxsize=4)
def _by_meaning(ver: int) -> dict:
    """Deutsche Bedeutung (klein) -> spanische Wörter."""
    out: dict[str, set[str]] = {}
    for w in _words(ver).values():
        for de in w["de"]:
            out.setdefault(de.lower(), set()).add(w["es"])
    return out


def word_id(form: str) -> str | None:
    """Das eine Wort, zu dem eine angetippte oder getippte Form am ehesten gehört: Grundform vor gebeugter Form,
    früheres im Kurs vor späterem. Funktionswörter und Wendungen zählen nicht."""
    form, ver = form.strip().lower(), version()
    words = _words(ver)
    for _ in range(3):  # wie beim Antippen: bis zu zwei angehängte Pronomen abtrennen
        if form in _glossary(ver):  # „Lola“ ist kein „lo“
            return None
        ids = [i for i in _form_ids(form, ver) if " " not in ARTICLE.sub("", words[i]["es"])]
        if ids:
            return next((i for i in ids if ARTICLE.sub("", words[i]["es"]).lower() == form), ids[0])
        shorter = ENCLITIC.sub("", form)
        if shorter == form or len(shorter) < 2:
            return None
        form = shorter
    return None


def _mid_sentence(text: str, m: re.Match) -> bool:
    before = text[: m.start()].rstrip(" \"'«“”„(")
    return bool(before) and before[-1] not in ".!?¿¡:…–-\n"


def word_ids(text: str) -> list[str]:
    """Inhaltswörter eines spanischen Textes, jedes einmal, in Lesereihenfolge. Großgeschriebenes mitten im Satz
    ist ein Name: „Me llamo Tomás“ übt nicht „tomar“."""
    if text.isupper():
        text = text.lower()
    tokens = (m for m in TOKEN.finditer(text) if not (m[0][0].isupper() and _mid_sentence(text, m)))
    found = (word_id(m[0]) for m in tokens)
    return list(dict.fromkeys(i for i in found if i))


def same_meaning(wid: str) -> list[str]:
    """Andere Wörter mit derselben Hauptbedeutung („antworten“: contestar, responder)."""
    w = words()[wid]
    return sorted(_by_meaning(version()).get(w["de"][0].lower(), set()) - {w["es"]})


@lru_cache(maxsize=4)
def _puzzles(ver: int) -> dict:
    return {p["id"]: p for p in Puzzle.objects.values()}


@lru_cache(maxsize=4)
def _clusters(ver: int) -> list:
    playable = set(settings.PLAYABLE_GAMES)
    out = []
    for c in Cluster.objects.prefetch_related("slots__game"):
        out.append(
            {
                "id": c.id,
                "level": c.level,
                "title": c.title,
                "blocks": c.blocks,
                "scenarios": c.scenarios,
                "word_count": c.words.count(),
                "slots": [
                    {
                        "id": s.id,
                        "game": s.game_id,
                        "name": s.game.name,
                        "focus": s.focus,
                        "tiers": s.tiers,
                        "auto": s.game.auto,
                        "ready": s.game_id in playable and bool(s.pool),
                    }
                    for s in c.slots.all()
                ],
            }
        )
    return out


@lru_cache(maxsize=4)
def _lessons(ver: int) -> dict:
    out: dict[str, Any] = {"lesson": [], "check": {}, "placement": [p.data for p in PlacementItem.objects.all()]}
    for L in Lesson.objects.all():
        d = {
            **L.data,
            "id": L.id,
            "cluster": L.cluster_id,
            "block": L.block,
            "seq": L.order,
        }  # seq: Kursreihenfolge ("order" sind Satzbau-Aufgaben)
        if L.kind == "check":
            out["check"][L.id] = d
        else:
            out["lesson"].append(d)
    return out


def lessons() -> list:
    """Alle Lektionen in Kursreihenfolge."""
    return _lessons(version())["lesson"]


def lesson(lid: str) -> dict | None:
    return next((x for x in lessons() if x["id"] == lid), None)


@lru_cache(maxsize=4)
def _scenarios(ver: int) -> list:
    levels = {c.id: c.level for c in Cluster.objects.all()}
    return [
        {**sc.data, "id": sc.id, "cluster": sc.cluster_id, "level": levels.get(sc.cluster_id, ""), "seq": sc.order}
        for sc in Scenario.objects.all()
    ]


def scenarios() -> list:
    """Alle Szenarien in Kursreihenfolge (Cluster für Cluster)."""
    return _scenarios(version())


def scenario(sid: str) -> dict | None:
    return next((x for x in scenarios() if x["id"] == sid), None)


@lru_cache(maxsize=4)
def _speech(ver: int) -> dict:
    row = SpeechSet.objects.filter(id="default").first()
    return row.data if row else {"sounds": {}, "pairs": []}


def speech() -> dict:
    """Laute (Tipps für Laut-Baustellen) und Minimalpaare."""
    return _speech(version())


def need_lesson(lid: str) -> dict:
    """Lektion, die es geben muss (aus gespeicherten Sitzungen oder Lernständen). Fehlt sie nach einem
    Inhaltsimport, kommt LookupError statt eines TypeError tief im Code."""
    L = lesson(lid)
    if L is None:
        raise LookupError(f"Lektion {lid} gibt es nicht (mehr)")
    return L


def need_scenario(sid: str) -> dict:
    sc = scenario(sid)
    if sc is None:
        raise LookupError(f"Szenario {sid} gibt es nicht (mehr)")
    return sc


@lru_cache(maxsize=4)
def _decks(ver: int) -> dict:
    return {
        d.id: {
            **{k: getattr(d, k) for k in ("id", "title", "license", "authors")},
            "cards": {c.id: {**c.data, "id": c.id, "type": c.type} for c in d.cards.all()},
        }
        for d in Deck.objects.prefetch_related("cards")
    }


def decks() -> dict:
    """Lernstapel nach id, jeweils mit allen Karten in ihrer Reihenfolge."""
    return _decks(version())


def import_problems() -> list[str]:
    """Pakete, die der letzte Import übersprungen hat, mit Grund."""
    row = ContentImport.objects.order_by("-id").values_list("stats", flat=True).first()
    return (row or {}).get("skipped", [])


def placement() -> list:
    return _lessons(version())["placement"]


def check(cid: str) -> dict | None:
    return _lessons(version())["check"].get(cid)


def checks() -> list:
    return list(_lessons(version())["check"].values())


@lru_cache(maxsize=4)
def _forms(ver: int) -> dict:
    """Wortform (klein) -> Wort-IDs. Quelle: Grundform und die beim Bauen erzeugten Formen (extra.inflected)."""
    out: dict[str, list[str]] = {}
    for w in _words(ver).values():
        bare = w["es"].lower().split(" ", 1)[1] if w["wt"] == "N" and " " in w["es"] else w["es"].lower()
        for f in {w["es"].lower(), bare, *w["extra"].get("inflected", [])}:
            out.setdefault(f, []).append(w["id"])
    return out


def is_word_form(form: str) -> bool:
    """Auch mit vergessenem Akzent: „comio“ ist die falsche Zeit zu „comía“, kein Tippfehler."""
    form, ver = form.lower(), version()
    return form in _forms(ver) or form in _glossary(ver) or _plain(form) in _forms_plain(ver)


def _plain(s: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn")


@lru_cache(maxsize=4)
def _forms_plain(ver: int) -> dict:
    out: dict[str, list[str]] = {}
    for f, ids in _forms(ver).items():
        out.setdefault(_plain(f), []).extend(ids)
    return out


@lru_cache(maxsize=4)
def _glossary(ver: int) -> dict:
    row = SpeechSet.objects.filter(id="glossary").first()
    return row.data.get("func", {}) if row else {}


TOKEN = re.compile(r"[a-záéíóúüñ]+", re.IGNORECASE)
ARTICLE = re.compile(r"^(el|la|los|las) ")
ENCLITIC = re.compile(r"(me|te|se|le|lo|la|nos|os|les|los|las)$")


def _form_ids(form: str, ver: int) -> list[str]:
    return list(dict.fromkeys(_forms(ver).get(form, []) + _forms_plain(ver).get(_plain(form), [])))


def lookup(form: str) -> list[dict]:
    """Wort antippen: Grundform(en) und Bedeutungen zu genau dieser Form. Funktionswörter aus dem Glossar;
    angehängte Pronomen werden abgetrennt (darme -> dar, córtalas -> cortar). Keine Teiltreffer."""
    form, ver = form.strip().lower(), version()
    if form in _glossary(ver):
        return [{"es": form, "de": _glossary(ver)[form]}]
    stem = form
    for _ in range(3):  # Form selbst, dann bis zu zwei Pronomen ab (dárselo -> dar)
        ids = _form_ids(stem, ver)
        if ids:
            words = _words(ver)
            hits = []
            for i in ids:  # gleiche Schreibung und Bedeutung nur einmal
                hit = {"es": words[i]["es"], "de": words[i]["de"]}
                if hit not in hits:
                    hits.append(hit)
            single = [h for h in hits if " " not in ARTICLE.sub("", h["es"])]  # Wendungen nur, wenn sonst nichts
            return single or hits[:3]
        shorter = ENCLITIC.sub("", stem)
        if shorter == stem or len(shorter) < 2:
            break
        stem = shorter
    return []


def search(q: str, limit: int = 20) -> list[str]:
    """Wort-IDs zu einer Eingabe: exakte Form (auch konjugiert oder im Plural), dann ohne Akzente,
    dann Wörter, deren Grundform so beginnt."""
    q = q.strip().lower()
    ver = version()
    ids = list(_forms(ver).get(q, [])) + list(_forms_plain(ver).get(_plain(q), []))
    if len(ids) < limit:
        p = _plain(q)
        ids += [
            w["id"]
            for w in _words(ver).values()
            if _plain(w["es"]).split(" ")[-1].startswith(p) or _plain(w["es"]).startswith(p)
        ]
    return list(dict.fromkeys(ids))[:limit]


def words() -> dict:
    return _words(version())


def puzzles() -> dict:
    return _puzzles(version())


def clusters() -> list:
    return _clusters(version())


def cluster(cid: str) -> dict | None:
    return next((c for c in clusters() if c["id"] == cid), None)


def slot(slot_id: int) -> dict | None:
    """Ein Spiel-Slot als Dict (inkl. Pool), oder None."""
    s = GameSlot.objects.select_related("game").filter(id=slot_id).first()
    if not s:
        return None
    return {
        "id": s.id,
        "cluster_id": s.cluster_id,
        "game": s.game_id,
        "name": s.game.name,
        "focus": s.focus,
        "tiers": s.tiers,
        "params": s.params,
        "pool": s.pool,
        "extra": s.extra,
    }
