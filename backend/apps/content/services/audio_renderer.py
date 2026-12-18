"""Rendert alle Audiodateien vorab, in einem Rutsch.

Jeder Clip bekommt einen Hash aus Engine, Stimme und Text als Dateinamen. Bereits gerenderte
Hashes werden übersprungen; ein zweiter Lauf erzeugt nur Neues oder Geändertes.
"""

import hashlib
import time
from pathlib import Path

from ..models import AudioClip, Puzzle, Word
from . import audio, spanish
from .audio import spoken
from .tts import DEFAULT_VOICE, ENGINES, to_opus

VERSION = "v2"  # v2: Opus 48 kbit/s statt 24 kbit/s voip – alle Clips neu
KINDS = ("word", "example", "puzzle", "sentence", "form")


def targets(only: set[str]):
    if "word" in only:
        for w in Word.objects.only("id", "es"):
            yield "word", w.id, spoken(w.es)
    if "example" in only:
        for w in Word.objects.exclude(ex_es="").only("id", "ex_es"):
            yield "example", w.id, w.ex_es
    if "puzzle" in only:
        for p in Puzzle.objects.only("id", "es"):
            yield "puzzle", p.id, p.es
    # Sätze und einzelne Wortformen (Antippen) aus Lektionen und Szenarien; ID ist der Text-Hash
    for kind, texts in (("sentence", spanish.sentences), ("form", spanish.forms)):
        if kind in only:
            for t in sorted(texts()):
                yield kind, clip_hash("text", "", t), t


def clip_hash(engine: str, voice: str, text: str) -> str:
    # nur Dateiname aus dem Inhalt, keine Sicherheitsfunktion
    return hashlib.sha1(f"{engine}|{voice}|{text}|{VERSION}".encode(), usedforsecurity=False).hexdigest()[:24]


def render(root: Path, engine: str, voice: str | None = None, only=KINDS, limit: int = 0, log=print) -> dict:
    voice = voice or DEFAULT_VOICE[engine]
    root = Path(root)
    root.mkdir(parents=True, exist_ok=True)
    queue = [(k, i, t, clip_hash(engine, voice, t)) for k, i, t in targets(set(only))]
    log(f"{len(queue)} Clips in der Warteschlange ({engine}, Stimme {voice})")

    existing = {p.stem: p for p in root.glob("*/*") if p.suffix in (".opus", ".wav")}
    todo = {h: text for _, _, text, h in queue if h not in existing}
    if limit:
        todo = dict(list(todo.items())[:limit])
    rest = "schon fertig oder über --limit" if limit else "schon fertig"
    log(f"{len(todo)} von {len(queue)} werden gerendert (Rest {rest})")
    every = max(1, min(200, len(todo) // 10))
    t0, done = time.time(), 0
    if todo:  # Engine nur laden, wenn es etwas zu rendern gibt (Piper braucht ein paar Sekunden)
        tts = ENGINES[engine](voice)
        for h, text in todo.items():
            sub = root / h[:2]
            sub.mkdir(exist_ok=True)
            wav, opus = sub / f"{h}.wav", sub / f"{h}.opus"
            tts.render(text, wav)
            existing[h] = opus if to_opus(wav, opus) else wav
            done += 1
            if done % every == 0:
                rate = done / (time.time() - t0)
                log(f"  {done}/{len(todo)} · {rate:.1f} Clips/s · noch ~{(len(todo) - done) / rate / 60:.0f} min")

    rows = [
        AudioClip(item_kind=k, item_id=i, text=t, voice=f"{engine}:{voice}", hash=h, file=f"{h[:2]}/{existing[h].name}")
        for k, i, t, h in queue
        if h in existing
    ]
    AudioClip.objects.bulk_create(
        rows,
        update_conflicts=True,
        unique_fields=["item_kind", "item_id"],
        update_fields=["text", "voice", "hash", "file"],
    )
    audio.bump()
    return {"rendered": done, "assigned": len(rows), "seconds": round(time.time() - t0)}
