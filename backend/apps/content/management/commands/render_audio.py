"""Rendert alle Audiodateien vorab, in einem Rutsch.

Jeder Clip bekommt einen Hash aus Engine, Stimme und Text als Dateinamen. Bereits gerenderte
Hashes werden übersprungen; ein zweiter Lauf erzeugt nur Neues oder Geändertes.

    python manage.py render_audio                  # alles mit TTS_ENGINE aus der .env
    python manage.py render_audio --only word      # nur Wörter
    python manage.py render_audio --engine dummy   # Testtöne statt Sprache
"""
import hashlib
import re
import time

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.content import services
from apps.content.models import AudioClip, Puzzle, Word
from apps.content.tts import DEFAULT_VOICE, ENGINES, to_opus

VERSION = "v1"
KINDS = ("word", "example", "puzzle")


def spoken(es: str) -> str:
    return re.sub(r"\s*\([^)]*\)", "", es).strip()   # „la carta (Brief)“ -> „la carta“


def targets(only):
    if "word" in only:
        for w in Word.objects.only("id", "es"):
            yield "word", w.id, spoken(w.es)
    if "example" in only:
        for w in Word.objects.exclude(ex_es="").only("id", "ex_es"):
            yield "example", w.id, w.ex_es
    if "puzzle" in only:
        for p in Puzzle.objects.only("id", "es"):
            yield "puzzle", p.id, p.es


class Command(BaseCommand):
    help = "Audio für alle Inhalte vorab rendern (Warteschlange, einmal durch)"

    def add_arguments(self, parser):
        parser.add_argument("--engine", default=settings.TTS_ENGINE, choices=sorted(ENGINES))
        parser.add_argument("--voice", default=None)
        parser.add_argument("--only", default=",".join(KINDS))
        parser.add_argument("--limit", type=int, default=0, help="höchstens so viele neue Clips (zum Testen)")

    def handle(self, *args, **o):
        engine_cls = ENGINES[o["engine"]]
        voice = o["voice"] or DEFAULT_VOICE[o["engine"]]
        only = set(o["only"].split(","))
        root = settings.AUDIO_DIR
        root.mkdir(parents=True, exist_ok=True)

        queue = []
        for kind, item_id, text in targets(only):
            h = hashlib.sha1(f"{o['engine']}|{voice}|{text}|{VERSION}".encode()).hexdigest()[:24]
            queue.append((kind, item_id, text, h))
        self.stdout.write(f"{len(queue)} Clips in der Warteschlange ({o['engine']}, Stimme {voice})")

        existing = {p.stem: p for p in root.glob("*/*") if p.suffix in (".opus", ".wav")}
        todo = {h: text for _, _, text, h in queue if h not in existing}
        if o["limit"]:
            todo = dict(list(todo.items())[: o["limit"]])
        engine = engine_cls(voice) if todo else None
        t0, done = time.time(), 0
        for h, text in todo.items():
            sub = root / h[:2]
            sub.mkdir(exist_ok=True)
            wav = sub / f"{h}.wav"
            engine.render(text, wav)
            opus = sub / f"{h}.opus"
            existing[h] = opus if to_opus(wav, opus) else wav
            done += 1
            if done % 200 == 0:
                rate = done / (time.time() - t0)
                self.stdout.write(f"  {done}/{len(todo)} · {rate:.1f} Clips/s · noch ~{(len(todo) - done) / rate / 60:.0f} min")

        rows = [AudioClip(item_kind=k, item_id=i, text=t, voice=f"{o['engine']}:{voice}", hash=h,
                          file=f"{h[:2]}/{existing[h].name}") for k, i, t, h in queue if h in existing]
        AudioClip.objects.bulk_create(rows, update_conflicts=True, unique_fields=["item_kind", "item_id"],
                                      update_fields=["text", "voice", "hash", "file"])
        services.bump_audio()
        self.stdout.write(self.style.SUCCESS(
            f"Fertig: {done} neu gerendert in {time.time() - t0:.0f} s, {len(rows)} Clips zugeordnet"))
