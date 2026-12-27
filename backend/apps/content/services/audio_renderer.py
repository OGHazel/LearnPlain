"""Rendert alle Audiodateien vorab, in einem Rutsch.

Jeder Clip bekommt einen Hash aus Engine, Stimme und Text als Dateinamen. Bereits gerenderte
Hashes werden übersprungen; ein zweiter Lauf erzeugt nur Neues oder Geändertes.
"""

import hashlib
import multiprocessing as mp
import os
import time
from concurrent.futures import ProcessPoolExecutor, as_completed
from concurrent.futures.process import BrokenProcessPool
from pathlib import Path

from ..models import AudioClip, Puzzle, Word
from . import audio, spanish
from .audio import spoken
from . import render_worker
from .tts import DEFAULT_VOICE, ENGINES

VERSION = "v2"  # v2: Opus 48 kbit/s statt 24 kbit/s voip – alle Clips neu
KINDS = ("word", "example", "puzzle", "sentence", "form")
BATCH = 16  # Clips je Auftrag an einen Arbeitsprozess
MAX_FAILED = 20  # so viele fehlerhafte Clips werden übersprungen, danach bricht der Lauf ab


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


def threads_per_worker(workers: int, cpus: int | None = None) -> int:
    """Rechen-Threads je Arbeitsprozess: die Kerne gleichmäßig aufteilen, mindestens einer."""
    return max(1, (cpus or os.cpu_count() or 1) // max(1, workers))


def render(
    root: Path, engine: str, voice: str | None = None, only=KINDS, limit: int = 0, log=print, workers: int = 1
) -> dict:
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

    failed: list[str] = []  # „Text: Fehler“ je übersprungenem Clip

    def finish(h: str, name: str, error: str):
        nonlocal done
        if error:
            failed.append(f"„{todo[h][:60]}“: {error}")
            if len(failed) > MAX_FAILED:
                raise RuntimeError(f"Mehr als {MAX_FAILED} Clips gescheitert, zuletzt {failed[-1]}")
            return
        existing[h] = root / h[:2] / name
        done += 1
        if done % every == 0:
            rate = done / max(time.time() - t0, 1e-6)
            log(f"  {done}/{len(todo)} · {rate:.1f} Clips/s · noch ~{(len(todo) - done) / rate / 60:.0f} min")

    workers = max(1, min(workers, len(todo)))
    try:
        if todo and workers == 1:  # Engine nur laden, wenn es etwas zu rendern gibt (Piper braucht ein paar Sekunden)
            tts = ENGINES[engine](voice)
            for h, text in todo.items():
                finish(*render_worker.try_file(tts, root, h, text))
        elif todo:  # mehrere Prozesse teilen sich die Warteschlange; jeder lädt die Stimme einmal
            threads = threads_per_worker(workers)
            log(f"{workers} Prozesse mit je {threads} Threads")
            items = list(todo.items())
            batches = [items[k : k + BATCH] for k in range(0, len(items), BATCH)]
            # ProcessPoolExecutor statt multiprocessing.Pool: stirbt ein Prozess oder scheitert das Laden der
            # Stimme, bricht er mit BrokenProcessPool ab, statt Prozesse endlos neu zu starten oder zu hängen
            ctx = mp.get_context("spawn")
            stop = ctx.Event()
            pool = ProcessPoolExecutor(
                workers, mp_context=ctx, initializer=render_worker.start, initargs=(engine, voice, threads, stop)
            )
            futures = [pool.submit(render_worker.work, str(root), b) for b in batches]
            try:
                for f in as_completed(futures):
                    for res in f.result():
                        finish(*res)
            except BrokenProcessPool as ex:
                raise RuntimeError(
                    "Arbeitsprozess abgestürzt oder Stimme nicht ladbar (Stimme vorhanden? genug RAM für "
                    f"{workers} Prozesse?). Ohne --workers zeigt der Lauf die genaue Meldung."
                ) from ex
            finally:  # Abbruch: Offenes verwerfen, laufende Clips zu Ende bringen und mitnehmen
                stop.set()
                pool.shutdown(cancel_futures=True)
                for f in futures:
                    if not f.cancelled() and not f.exception():
                        existing.update({h: root / h[:2] / name for h, name, _ in f.result() if name})
    finally:  # auch bei Abbruch (Fehler, Strg+C): was fertig ist, kommt in die App
        rows = [
            AudioClip(
                item_kind=k, item_id=i, text=t, voice=f"{engine}:{voice}", hash=h, file=f"{h[:2]}/{existing[h].name}"
            )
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
    return {"rendered": done, "assigned": len(rows), "seconds": round(time.time() - t0), "failed": failed}
