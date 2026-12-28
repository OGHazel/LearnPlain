"""TTS-Engines für das Vorab-Rendering. Jede Engine schreibt eine WAV-Datei."""

import math
import shutil
import struct
import subprocess
import wave
from importlib.util import find_spec
from pathlib import Path

from django.conf import settings


class Engine:
    name = "base"

    def __init__(self, voice: str):
        self.voice = voice

    def render(self, text: str, out_wav: Path) -> None:
        raise NotImplementedError


def _piper_voice():
    """PiperVoice aus piper-tts (ab 1.3); das Modul heißt neu piper_tts, früher piper."""
    try:
        from piper_tts import PiperVoice  # noqa: PLC0415
    except ImportError:
        from piper import PiperVoice  # type: ignore[no-redef, unused-ignore]  # noqa: PLC0415
    return PiperVoice


class PiperEngine(Engine):
    """Piper (CPU). Stimme = Dateiname ohne .onnx im voices-Ordner, z. B. es_ES-davefx-medium."""

    name = "piper"

    def __init__(self, voice):
        super().__init__(voice)
        self.model = settings.VOICES_DIR / f"{voice}.onnx"
        if not self.model.exists():
            raise FileNotFoundError(f"Piper-Stimme fehlt: {self.model} (siehe README, Abschnitt Audio)")
        # Stimme einmal laden; früher startete jeder Clip ein eigenes piper-Programm samt Modell (Sekunden je Clip)
        self.tts = _piper_voice().load(self.model)

    def render(self, text, out_wav):
        with wave.open(str(out_wav), "wb") as w:
            self.tts.synthesize_wav(text, w)


class KokoroEngine(Engine):
    """Kokoro (CPU). Stimme z. B. ef_dora, em_alex, em_santa. Läuft im eigenen Render-Container
    (backend/Dockerfile.kokoro, Python 3.12), weil kokoro kein Python 3.14 unterstützt."""

    name = "kokoro"
    RATE = 24000

    def __init__(self, voice):
        super().__init__(voice)
        from kokoro import KPipeline  # noqa: PLC0415  (optional, schwere Abhängigkeit)

        self.pipe = KPipeline(lang_code="e", repo_id="hexgrad/Kokoro-82M")  # e = Spanisch

    def render(self, text, out_wav):
        import numpy as np  # noqa: PLC0415  (kommt mit kokoro)

        audio = np.concatenate([np.asarray(a, dtype=np.float32) for _, _, a in self.pipe(text, voice=self.voice)])
        pcm = (np.clip(audio, -1.0, 1.0) * 32767).astype("<i2")
        with wave.open(str(out_wav), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(self.RATE)
            w.writeframes(pcm.tobytes())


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
# Optionale Pakete je Engine (eines davon genügt) und wie man sie bekommt
NEEDS = {
    "piper": (
        ("piper_tts", "piper"),
        "Piper ist nicht installiert (GPL, deshalb nur auf Wunsch): "
        "docker compose build --build-arg WITH_PIPER=1 backend, danach docker compose up -d",
    ),
    "kokoro": (
        ("kokoro",),
        "Kokoro läuft nur im eigenen Container: "
        "docker compose --profile kokoro run --rm kokoro python manage.py render_audio --engine kokoro",
    ),
}


class EngineMissing(Exception):
    """Die Engine ist nicht installiert; der Text sagt, wie man sie bekommt."""


def check(engine: str) -> None:
    """Ist die Engine installiert? Sucht nur, lädt nichts: Kokoro belegt sonst auch im Hauptprozess Speicher."""
    modules, hint = NEEDS.get(engine, ((), ""))
    if modules and not any(find_spec(m) for m in modules):
        raise EngineMissing(hint)


DEFAULT_VOICE = {"piper": "es_ES-davefx-medium", "kokoro": "ef_dora", "dummy": "ton"}


def to_opus(wav: Path, opus: Path) -> bool:
    """WAV nach Opus (48 kbit/s, volle Bandbreite; „voip“ schnitt die Höhen ab). Ohne ffmpeg bleibt es bei WAV."""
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
            "48k",
            "-application",
            "audio",
            str(opus),
        ],
        check=True,
    )
    wav.unlink()
    return True
