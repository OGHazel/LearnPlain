"""Lernstapel lesen, prüfen und importieren. Aufbau von karten.toml: packages/README.md"""

import re
import tomllib

from django.db import transaction

from ..models import Card, Deck
from .packages import Package, PackageError

FILE = "karten.toml"
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,38}")  # mit „stapel:“ davor höchstens 80 Zeichen
TYPES = ("qa", "cloze", "choice")
GAP = "___"
MAX_CARDS = 5000
MAX_TEXT = 1000
FIELDS = {"id", "type", "q", "a", "wrong", "why", "source"}


def load(p: Package) -> list[dict]:
    """Alle Karten eines Stapels, geprüft. Der erste Fehler bricht mit Datei, Karte und Grund ab."""
    where = f"Paket „{p.path.name}“, {FILE}"
    try:
        data = tomllib.loads((p.path / FILE).read_text(encoding="utf-8-sig"))  # -sig: mit und ohne BOM
    except FileNotFoundError:
        raise PackageError(f"{where}: Datei fehlt") from None
    except UnicodeDecodeError:
        raise PackageError(f"{where}: bitte als UTF-8 speichern") from None
    except tomllib.TOMLDecodeError as ex:
        raise PackageError(f"{where}: kein gültiges TOML ({ex})") from None
    cards = data.get("cards", [])
    if not isinstance(cards, list) or not all(isinstance(c, dict) for c in cards):
        raise PackageError(f"{where}: cards muss eine Liste sein, je Karte ein Abschnitt [[cards]]")
    if not cards:
        raise PackageError(f"{where}: keine Karten gefunden (je Karte ein Abschnitt [[cards]])")
    if len(cards) > MAX_CARDS:
        raise PackageError(f"{where}: höchstens {MAX_CARDS} Karten je Stapel")
    seen: set[str] = set()
    return [_card(c, n, where, seen) for n, c in enumerate(cards, 1)]


def _card(c: dict, n: int, where: str, seen: set[str]) -> dict:
    cid = c.get("id")
    if not isinstance(cid, str) or not ID.fullmatch(cid):
        raise PackageError(f"{where}, Karte {n}: id braucht Kleinbuchstaben, Ziffern und Bindestriche (höchstens 39)")
    here = f"{where}, Karte {n} – {cid}"
    if cid in seen:
        raise PackageError(f"{here}: id ist doppelt")
    seen.add(cid)
    if unknown := sorted(set(c) - FIELDS):
        raise PackageError(f"{here}: unbekanntes Feld „{unknown[0]}“ (möglich: {', '.join(sorted(FIELDS))})")
    if c.get("type") not in TYPES:
        raise PackageError(f"{here}: type „{c.get('type')}“ gibt es nicht (möglich: {', '.join(TYPES)})")

    out = {"id": cid, "type": c["type"], "q": _text(c, "q", here), "source": _text(c, "source", here)}
    out["a"] = _texts(c, "a", here)
    out["why"] = _text(c, "why", here) if "why" in c else ""
    if c["type"] == "cloze" and out["q"].count(GAP) != 1:
        raise PackageError(f"{here}: q braucht genau eine Lücke {GAP}")
    if c["type"] == "choice":
        out["wrong"] = _texts(c, "wrong", here)
        options = [out["a"][0], *out["wrong"]]
        if len(set(options)) != len(options) or len(options) > 6:
            raise PackageError(
                f"{here}: wrong braucht 1 bis 5 falsche Antworten, alle verschieden und ohne die richtige"
            )
    return out


def _text(c: dict, key: str, here: str, value=None) -> str:
    v = c.get(key) if value is None else value
    if v is None:
        raise PackageError(f"{here}: {key} fehlt")
    if not isinstance(v, str) or not v.strip() or len(v) > MAX_TEXT:
        raise PackageError(f"{here}: {key} muss ein Text mit 1 bis {MAX_TEXT} Zeichen sein")
    if "\0" in v:
        raise PackageError(f"{here}: {key} enthält ein Nullzeichen")
    return v.strip()


def _texts(c: dict, key: str, here: str) -> list[str]:
    """Ein Text oder eine Liste von Texten."""
    v = c.get(key)
    if v is None:
        raise PackageError(f"{here}: {key} fehlt")
    values = v if isinstance(v, list) else [v]
    if not 1 <= len(values) <= 20:
        raise PackageError(f"{here}: {key} braucht 1 bis 20 Einträge")
    return [_text(c, key, here, x) for x in values]


@transaction.atomic
def save(p: Package, cards: list[dict], order: int) -> None:
    deck, _ = Deck.objects.update_or_create(
        id=p.id,
        defaults={
            "title": p.title,
            "version": p.version,
            "license": p.license,
            "authors": list(p.authors),
            "order": order,
        },
    )
    deck.cards.all().delete()  # der Lernstand hängt an der Karten-id, nicht an der Zeile
    Card.objects.bulk_create(
        Card(
            id=f"{p.id}:{c['id']}",
            deck=deck,
            order=n,
            type=c["type"],
            data={k: v for k, v in c.items() if k not in ("id", "type")},
        )
        for n, c in enumerate(cards)
    )
