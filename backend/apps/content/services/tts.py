"""TTS-Engines für das Vorab-Rendering. Jede Engine schreibt eine WAV-Datei."""

import math
import shutil
import struct
import subprocess
import wave
from pathlib import Path

from django.conf import settings


class Engine:
    name = "base"

    def __init__(self, voice: str):
        self.voice = voice

    def render(self, text: str, out_wav: Path) -> None:
        raise NotImplementedError


class PiperEngine(Engine):
    """Piper (CPU). Stimme = Dateiname ohne .onnx im voices-Ordner, z. B. es_ES-davefx-medium."""

    name = "piper"

    def __init__(self, voice):
        super().__init__(voice)
        self.model = settings.VOICES_DIR / f"{voice}.onnx"
        if not self.model.exists():
            raise FileNotFoundError(f"Piper-Stimme fehlt: {self.model} (siehe README, Abschnitt Audio)")
        self.bin = shutil.which("piper") or "piper"

    def render(self, text, out_wav):
        # feste Argumente, der Text geht über stdin
        subprocess.run(  # noqa: S603
            [self.bin, "--model", str(self.model), "--output_file", str(out_wav)],
            input=text.encode("utf-8"),
            check=True,
            capture_output=True,
        )


class KokoroEngine(Engine):
    """Kokoro (GPU oder CPU). Stimme z. B. ef_dora, em_alex. Braucht `pip install kokoro soundfile`."""

    name = "kokoro"

    def __init__(self, voice):
        super().__init__(voice)
        from kokoro import KPipeline  # noqa: PLC0415  (optional, schwere Abhängigkeit)

        self.pipe = KPipeline(lang_code="e")

    def render(self, text, out_wav):
        import numpy as np
        import soundfile as sf

        parts = [a for _, _, a in self.pipe(text, voice=self.voice)]
        sf.write(str(out_wav), np.concatenate(parts), 24000)


class DummyEngine(Engine):
    """Kurzer Ton statt Sprache. Für Tests und für Entwicklung ohne Stimmen."""

    name = "dummy"

    def render(self, text, out_wav):
        rate, secs = 16000, min(2.0, 0.2 + 0.05 * len(text))
        with wave.open(str(out_wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(rate)
            w.writeframes(
                b"".join(
                    struct.pack("<h", int(3000 * math.sin(2 * math.pi * 440 * i / rate)))
                    for i in range(int(rate * secs))
                )
            )


ENGINES = {"piper": PiperEngine, "kokoro": KokoroEngine, "dummy": DummyEngine}
DEFAULT_VOICE = {"piper": "es_ES-davefx-medium", "kokoro": "ef_dora", "dummy": "ton"}


def to_opus(wav: Path, opus: Path) -> bool:
    """WAV nach Opus (24 kbit/s, Sprache). Ohne ffmpeg bleibt es bei WAV."""
    if not shutil.which("ffmpeg"):
        return False
    # feste Argumente, ffmpeg wurde oben im PATH gefunden
    subprocess.run(  # noqa: S603
        [  # noqa: S607
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-i",
            str(wav),
            "-c:a",
            "libopus",
            "-b:a",
            "24k",
            "-application",
            "voip",
            str(opus),
        ],
        check=True,
    )
    wav.unlink()
    return True
