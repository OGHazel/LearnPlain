"""Importiert den content-Ordner (JSON) in die Datenbank.

Läuft idempotent: vorhandene Einträge werden aktualisiert, nicht mehr vorhandene gelöscht.
Ausführen nach jeder Inhaltsänderung (beim Container-Start passiert es automatisch).
"""
import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.content.models import Cluster, ContentImport, GameSlot, GameType, Puzzle, Text, Word
from apps.content.services import invalidate

WORD_FIELDS = {"id", "es", "de", "wt", "g", "kind", "scen", "ex", "ff", "mn", "e", "cl", "lvl"}


def read(path: Path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


class Command(BaseCommand):
    help = "Inhalte aus dem content-Ordner importieren"

    def add_arguments(self, parser):
        parser.add_argument("--dir", default=str(settings.CONTENT_DIR))

    @transaction.atomic
    def handle(self, *args, **opts):
        root = Path(opts["dir"])
        if not (root / "clusters.json").exists():
            raise CommandError(f"Kein content-Ordner unter {root}")
        clusters = read(root / "clusters.json")["clusters"]
        games = read(root / "games.json")
        stats = {"clusters": 0, "words": 0, "texts": 0, "puzzles": 0, "slots": 0}

        keep = {"cl": [], "w": [], "t": [], "p": []}
        for order, c in enumerate(clusters):
            Cluster.objects.update_or_create(id=c["id"], defaults=dict(
                order=order, level=c["level"], half=c.get("half", ""), title=c["title"],
                blocks=c.get("blocks", []), scenarios=c.get("scenarios", []), new_words=c.get("newWords", 0)))
            keep["cl"].append(c["id"])
            folder = root / c["id"]
            words = read(folder / "words.json") if (folder / "words.json").exists() else []
            objs = []
            for i, w in enumerate(words):
                ex = w.get("ex") or ["", ""]
                objs.append(Word(
                    id=w["id"], cluster_id=c["id"], order=i, es=w["es"], de=w.get("de", []), wt=w["wt"],
                    gender=w.get("g", "") if w["wt"] == "N" else "", kind=w.get("kind", "core"),
                    scen=w.get("scen", []), ex_es=ex[0], ex_de=ex[1], ff=w.get("ff", ""), mn=w.get("mn", ""),
                    emoji=w.get("e", ""), extra={k: v for k, v in w.items() if k not in WORD_FIELDS}))
            Word.objects.bulk_create(objs, update_conflicts=True, unique_fields=["id"], update_fields=[
                "cluster", "order", "es", "de", "wt", "gender", "kind", "scen", "ex_es", "ex_de", "ff", "mn", "emoji", "extra"])
            keep["w"] += [o.id for o in objs]
            stats["words"] += len(objs)

            texts = read(folder / "texts.json").get("texts", []) if (folder / "texts.json").exists() else []
            for t in texts:
                Text.objects.update_or_create(id=t["id"], defaults=dict(
                    cluster_id=c["id"], scen=t.get("scen"), kind=t.get("kind", ""), title=t.get("title", ""), data=t))
                keep["t"].append(t["id"])
            stats["texts"] += len(texts)

            if (folder / "puzzles.json").exists():
                for p in read(folder / "puzzles.json")["items"]:
                    Puzzle.objects.update_or_create(id=p["id"], defaults=dict(
                        cluster_id=c["id"], scen=p["scen"], es=p["es"], de=p["de"], traps=p.get("traps", [])))
                    keep["p"].append(p["id"])
                    stats["puzzles"] += 1

        for g in games["games"]:
            GameType.objects.update_or_create(id=g["id"], defaults=dict(
                name=g["name"], skill=g["skill"], input=g["input"], auto=g["auto"],
                levels=g["levels"], params=g["params"], source=g.get("source", "")))

        GameSlot.objects.all().delete()   # Slots sind komplett abgeleitet, einfach neu anlegen
        for c in clusters:
            path = root / "games" / f"{c['id']}.json"
            if not path.exists():
                self.stderr.write(f"Warnung: {path} fehlt (tools/build_games.py ausführen)")
                continue
            for order, s in enumerate(read(path)["slots"]):
                extra = {k: s[k] for k in ("traps", "scen", "tenses", "trap_sentences", "status", "warn") if k in s}
                GameSlot.objects.create(cluster_id=c["id"], order=order, game_id=s["game"], focus=s["focus"],
                                        tiers=s["tiers"], params=s.get("params", {}), pool=s.get("pool", {}), extra=extra)
                stats["slots"] += 1

        Word.objects.exclude(id__in=keep["w"]).delete()
        Text.objects.exclude(id__in=keep["t"]).delete()
        Puzzle.objects.exclude(id__in=keep["p"]).delete()
        Cluster.objects.exclude(id__in=keep["cl"]).delete()
        stats["clusters"] = len(keep["cl"])
        ContentImport.objects.create(stats=stats)
        transaction.on_commit(invalidate)
        self.stdout.write(self.style.SUCCESS(
            f"Import fertig: {stats['clusters']} Cluster, {stats['words']} Wörter, {stats['texts']} Texte, "
            f"{stats['puzzles']} Puzzles, {stats['slots']} Spiele"))
