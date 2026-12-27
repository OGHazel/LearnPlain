"""Arbeitsprozess für render_audio --workers (Aufgabe 15). Bewusst ohne Modelle: der Prozess startet frisch
(spawn), richtet Django ein, lädt die Stimme einmal und rendert dann Clip für Clip; die Datenbank schreibt
nur der Hauptprozess."""

import os
from pathlib import Path

from .tts import ENGINES, Engine, to_opus

_tts: Engine | None = None


def render_file(tts: Engine, root: Path, h: str, text: str) -> Path:
    """Ein Clip: WAV rendern, nach Opus wandeln. Gibt die fertige Datei zurück. Geschrieben wird unter einem
    vorläufigen Namen: Stirbt der Prozess dabei, hält der nächste Lauf den Rest nicht für einen fertigen Clip."""
    sub = root / h[:2]
    sub.mkdir(exist_ok=True)
    wav, opus = sub / f"{h}.part.wav", sub / f"{h}.part.opus"
    tts.render(text, wav)
    part = opus if to_opus(wav, opus) else wav
    return part.replace(sub / f"{h}{part.suffix}")


def start(engine: str, voice: str, threads: int) -> None:
    """Initialisierung je Prozess: Rechen-Threads begrenzen, dann Stimme laden."""
    for var in ("OMP_NUM_THREADS", "MKL_NUM_THREADS"):
        os.environ[var] = str(threads)
    import django  # noqa: PLC0415

    django.setup()
    try:
        import torch  # noqa: PLC0415  (nur im Kokoro-Container vorhanden)

        torch.set_num_threads(threads)
    except ImportError:
        pass
    global _tts
    _tts = ENGINES[engine](voice)


def try_file(tts: Engine, root: Path, h: str, text: str) -> tuple[str, str, str]:
    """Wie render_file, aber ein Fehler betrifft nur diesen Clip: (Hash, Dateiname oder "", Fehlertext)."""
    try:
        return h, render_file(tts, root, h, text).name, ""
    except Exception as ex:  # noqa: BLE001  (Stimmen werfen beliebige Fehler; der Lauf nennt sie am Ende)
        return h, "", f"{type(ex).__name__}: {ex}"


def work(root: str, batch: list[tuple[str, str]]) -> list[tuple[str, str, str]]:
    """Ein Paket Clips rendern."""
    if _tts is None:
        raise RuntimeError("Arbeitsprozess ohne Stimme: start() lief nicht")
    return [try_file(_tts, Path(root), h, text) for h, text in batch]
