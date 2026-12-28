"""Inhaltspakete finden und prüfen. Ein Paket ist ein Ordner unter packages/ mit einem Steckbrief paket.toml
(Aufbau: packages/README.md). Pakete enthalten nur Daten: Beim Import wird nichts aus ihnen ausgeführt."""

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

MANIFEST = "paket.toml"
FORMAT = 1  # Paketformat, das diese App versteht
KINDS = ("course", "deck")  # course: kompletter Kurs; deck: Lernstapel mit Karten
ID = re.compile(r"[a-z0-9][a-z0-9-]{0,39}")
VERSION = re.compile(r"\d+\.\d+\.\d+")
MAX = {"title": 200, "version": 20, "license": 80}  # Zeichen, wie in der Tabelle Deck
MAX_AUTHOR = 200


class PackageError(Exception):
    pass


@dataclass(frozen=True)
class Package:
    id: str
    kind: str
    title: str
    version: str
    license: str
    authors: tuple[str, ...]
    path: Path


def _load(folder: Path) -> Package:
    where = f"Paket „{folder.name}“, {MANIFEST}"
    try:
        data = tomllib.loads((folder / MANIFEST).read_text(encoding="utf-8-sig"))  # -sig: mit und ohne BOM
    except FileNotFoundError:
        raise PackageError(f"Paket „{folder.name}“: {MANIFEST} fehlt (Aufbau: packages/README.md)") from None
    except UnicodeDecodeError:
        raise PackageError(f"{where}: bitte als UTF-8 speichern") from None
    except tomllib.TOMLDecodeError as ex:
        raise PackageError(f"{where}: kein gültiges TOML ({ex})") from None

    fmt = data.get("format")
    if type(fmt) is not int:
        raise PackageError(f"{where}: format fehlt oder ist keine Zahl")
    if fmt != FORMAT:
        raise PackageError(f"{where}: Format {fmt} passt nicht, diese App versteht Format {FORMAT}")
    for key in ("id", "kind", "title", "version", "license"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise PackageError(f"{where}: {key} fehlt oder ist kein Text")
    authors = data.get("authors")
    if not isinstance(authors, list) or not authors or not all(isinstance(a, str) and a.strip() for a in authors):
        raise PackageError(f"{where}: authors braucht mindestens einen Namen")
    for key, limit, values in [(k, n, [data[k]]) for k, n in MAX.items()] + [("authors", MAX_AUTHOR, authors)]:
        if any(len(v) > limit or "\0" in v for v in values):
            raise PackageError(f"{where}: {key} darf höchstens {limit} Zeichen und kein Nullzeichen enthalten")
    if not ID.fullmatch(data["id"]):
        raise PackageError(f"{where}: id darf nur Kleinbuchstaben, Ziffern und Bindestriche enthalten (höchstens 40)")
    if not VERSION.fullmatch(data["version"]):
        raise PackageError(f"{where}: version braucht die Form 1.0.0")
    if data["kind"] not in KINDS:
        raise PackageError(f"{where}: kind „{data['kind']}“ kennt die App nicht (möglich: {', '.join(KINDS)})")
    return Package(
        id=data["id"],
        kind=data["kind"],
        title=data["title"],
        version=data["version"],
        license=data["license"],
        authors=tuple(authors),
        path=folder,
    )


def scan(root: Path) -> tuple[list[Package], list[PackageError]]:
    """Alle Pakete unter root, nach Ordnername, und was an den übrigen kaputt ist."""
    root = Path(root)
    folders = sorted(d for d in root.iterdir() if d.is_dir() and d.name[0] not in "._") if root.is_dir() else []
    out: dict[str, Package] = {}
    errors: list[PackageError] = []
    for d in folders:
        try:
            p = _load(d)
            if p.id in out:
                raise PackageError(f"Pakete „{out[p.id].path.name}“ und „{d.name}“ haben dieselbe id „{p.id}“")
            out[p.id] = p
        except PackageError as ex:
            errors.append(ex)
    return list(out.values()), errors


def discover(root: Path) -> list[Package]:
    """Wie scan, aber ein kaputtes Paket ist ein Fehler."""
    found, errors = scan(root)
    if errors:
        raise errors[0]
    return found


def course(root: Path) -> Package:
    """Der Kurs. Es gibt genau einen: Lernpfad und Einstufung laufen über seine Lektionen."""
    packages, errors = scan(root)
    found = [p for p in packages if p.kind == "course"]
    if not found and errors:
        raise errors[0]  # vermutlich ist er das kaputte Paket
    if not found:
        raise PackageError(f"Kein Kurs unter {root} gefunden")
    if len(found) > 1:
        names = ", ".join(p.id for p in found)
        raise PackageError(
            f"Mehrere Kurse gefunden ({names}), die App kann genau einen: bitte nur einen Ordner behalten"
        )
    return found[0]
