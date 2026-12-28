"""Importiert ein Inhaltspaket (JSON) in die Datenbank.

Idempotent: vorhandene Einträge werden aktualisiert, nicht mehr vorhandene gelöscht.
"""

from pathlib import Path

from django.db import transaction

from ..models import (
    Cluster,
    Deck,
    ContentImport,
    GameSlot,
    GameType,
    Lesson,
    PlacementItem,
    Puzzle,
    Scenario,
    SpeechSet,
    Text,
    Word,
)
from . import catalog, course_check, decks, packages
from .course_check import read as _read

WORD_FIELDS = {"id", "es", "de", "wt", "g", "kind", "scen", "ex", "ff", "mn", "e", "cl", "lvl"}
SLOT_EXTRA = ("traps", "scen", "tenses", "trap_sentences", "status", "warn")


def _word(w: dict, cid: str, order: int, forms: dict) -> Word:
    ex = w.get("ex") or ["", ""]
    extra = {k: v for k, v in w.items() if k not in WORD_FIELDS}
    if w["id"] in forms:
        extra["inflected"] = forms[w["id"]]["flat"]  # alle Formen, für die Suche (tools/build_forms.py)
        if "table" in forms[w["id"]]:
            extra["table"] = forms[w["id"]]["table"]  # Zeiten und Personen, Mehrzahl … für die Wortkarte
    return Word(
        id=w["id"],
        cluster_id=cid,
        order=order,
        es=w["es"],
        de=w.get("de", []),
        wt=w["wt"],
        gender=w.get("g", "") if w["wt"] == "N" else "",
        kind=w.get("kind", "core"),
        scen=w.get("scen", []),
        ex_es=ex[0],
        ex_de=ex[1],
        ff=w.get("ff", ""),
        mn=w.get("mn", ""),
        emoji=w.get("e", ""),
        extra=extra,
    )


def import_packages(root: Path, warn=print) -> dict:
    """Kurs und Lernstapel importieren. Ohne heilen Kurs passiert nichts; ein kaputter Stapel wird übersprungen
    und behält seinen bisherigen Stand."""
    p = packages.course(root)
    found, errors = packages.scan(root)
    problems = [str(ex) for ex in errors]
    with transaction.atomic():
        ready = []
        for d in (x for x in found if x.kind == "deck"):
            try:
                ready.append((d, decks.load(d)))
            except packages.PackageError as ex:
                problems.append(str(ex))
        info = {"package": p.id, "package_version": p.version, "decks": len(ready), "skipped": problems}
        stats = import_all(p.path, warn, info)
        for order, (d, cards) in enumerate(ready):
            decks.save(d, cards, order)
        if not errors:  # bei kaputtem Steckbrief ist unklar, welcher Stapel gemeint ist: lieber nichts löschen
            Deck.objects.exclude(id__in=[x.id for x in found if x.kind == "deck"]).delete()
    for text in problems:
        warn(f"Übersprungen: {text}")
    return stats


@transaction.atomic
def import_all(root: Path, warn=print, package: dict | None = None) -> dict:
    root = Path(root)
    course_check.check(root)  # vor der ersten Änderung: Was hier durchkommt, kann der Import schreiben
    clusters = _read(root / "clusters.json")["clusters"]
    games = _read(root / "games.json")
    forms = _read(root / "forms.json") if (root / "forms.json").exists() else {}
    stats = {"clusters": 0, "words": 0, "texts": 0, "puzzles": 0, "slots": 0, "lessons": 0, "scenarios": 0}
    keep: dict[str, list[str]] = {"cl": [], "w": [], "t": [], "p": [], "l": [], "s": []}

    for order, c in enumerate(clusters):
        Cluster.objects.update_or_create(
            id=c["id"],
            defaults=dict(
                order=order,
                level=c["level"],
                half=c.get("half", ""),
                title=c["title"],
                blocks=c.get("blocks", []),
                scenarios=c.get("scenarios", []),
                new_words=c.get("newWords", 0),
            ),
        )
        keep["cl"].append(c["id"])
        folder = root / c["id"]

        words = _read(folder / "words.json") if (folder / "words.json").exists() else []
        objs = [_word(w, c["id"], i, forms) for i, w in enumerate(words)]
        Word.objects.bulk_create(
            objs,
            update_conflicts=True,
            unique_fields=["id"],
            update_fields=[
                "cluster",
                "order",
                "es",
                "de",
                "wt",
                "gender",
                "kind",
                "scen",
                "ex_es",
                "ex_de",
                "ff",
                "mn",
                "emoji",
                "extra",
            ],
        )
        keep["w"] += [o.id for o in objs]
        stats["words"] += len(objs)

        texts = _read(folder / "texts.json").get("texts", []) if (folder / "texts.json").exists() else []
        for t in texts:
            Text.objects.update_or_create(
                id=t["id"],
                defaults=dict(
                    cluster_id=c["id"], scen=t.get("scen"), kind=t.get("kind", ""), title=t.get("title", ""), data=t
                ),
            )
            keep["t"].append(t["id"])
        stats["texts"] += len(texts)

        if (folder / "puzzles.json").exists():
            for p in _read(folder / "puzzles.json")["items"]:
                Puzzle.objects.update_or_create(
                    id=p["id"],
                    defaults=dict(cluster_id=c["id"], scen=p["scen"], es=p["es"], de=p["de"], traps=p.get("traps", [])),
                )
                keep["p"].append(p["id"])
                stats["puzzles"] += 1

        if (folder / "lessons.json").exists():
            les = _read(folder / "lessons.json")
            for L in les.get("lessons", []) + ([{**les["check"], "kind": "check"}] if les.get("check") else []):
                Lesson.objects.update_or_create(
                    id=L["id"],
                    defaults=dict(
                        cluster_id=c["id"],
                        order=len(keep["l"]),
                        kind=L.get("kind", "lesson"),
                        block=L.get("block"),
                        title=L["title"],
                        data=L,
                    ),
                )
                keep["l"].append(L["id"])
                stats["lessons"] += 1

        if (folder / "scenarios.json").exists():
            for sc in _read(folder / "scenarios.json").get("scenarios", []):
                Scenario.objects.update_or_create(
                    id=sc["id"], defaults=dict(cluster_id=c["id"], order=len(keep["s"]), title=sc["title"], data=sc)
                )
                keep["s"].append(sc["id"])
                stats["scenarios"] += 1

    PlacementItem.objects.all().delete()  # abgeleitet, einfach neu anlegen
    if (root / "placement.json").exists():
        PlacementItem.objects.bulk_create(
            [PlacementItem(order=i, data=it) for i, it in enumerate(_read(root / "placement.json")["items"])]
        )

    if (root / "speech.json").exists():
        SpeechSet.objects.update_or_create(id="default", defaults={"data": _read(root / "speech.json")})
    if (root / "glossary.json").exists():  # Funktionswörter für „Wort antippen“; gleiche Tabelle, eigene ID
        SpeechSet.objects.update_or_create(id="glossary", defaults={"data": _read(root / "glossary.json")})

    for g in games["games"]:
        GameType.objects.update_or_create(
            id=g["id"],
            defaults=dict(
                name=g["name"],
                skill=g["skill"],
                input=g["input"],
                auto=g["auto"],
                levels=g["levels"],
                params=g["params"],
                source=g.get("source", ""),
            ),
        )

    GameSlot.objects.all().delete()  # Slots sind komplett abgeleitet, einfach neu anlegen
    for c in clusters:
        path = root / "games" / f"{c['id']}.json"
        if not path.exists():
            warn(f"Warnung: {path} fehlt (tools/build_games.py ausführen)")
            continue
        for order, s in enumerate(_read(path)["slots"]):
            GameSlot.objects.create(
                cluster_id=c["id"],
                order=order,
                game_id=s["game"],
                focus=s["focus"],
                tiers=s["tiers"],
                params=s.get("params", {}),
                pool=s.get("pool", {}),
                extra={k: s[k] for k in SLOT_EXTRA if k in s},
            )
            stats["slots"] += 1

    Word.objects.exclude(id__in=keep["w"]).delete()
    Text.objects.exclude(id__in=keep["t"]).delete()
    Puzzle.objects.exclude(id__in=keep["p"]).delete()
    Lesson.objects.exclude(id__in=keep["l"]).delete()
    Scenario.objects.exclude(id__in=keep["s"]).delete()
    Cluster.objects.exclude(id__in=keep["cl"]).delete()
    stats["clusters"] = len(keep["cl"])
    ContentImport.objects.create(stats={**stats, **(package or {})})
    transaction.on_commit(catalog.invalidate)
    return stats
