"""Audio-Rendering (Aufgabe 11): Piper lädt die Stimme einmal, Opus in Sprachqualität, ehrliche Meldung."""

import wave

from apps.content.services import audio_renderer, tts


class FakeVoice:
    loads = 0

    @classmethod
    def load(cls, path):
        cls.loads += 1
        return cls()

    def synthesize_wav(self, text, wav_file):
        wav_file.setnchannels(1)
        wav_file.setsampwidth(2)
        wav_file.setframerate(22050)
        wav_file.writeframes(b"\0\0" * 100)


def test_piper_loads_voice_once_for_many_clips(tmp_path, settings, monkeypatch):
    settings.VOICES_DIR = tmp_path
    (tmp_path / "es_ES-test-medium.onnx").write_bytes(b"x")
    FakeVoice.loads = 0
    monkeypatch.setattr(tts, "_piper_voice", lambda: FakeVoice, raising=False)

    engine = tts.PiperEngine("es_ES-test-medium")
    for i in range(3):
        engine.render(f"hola {i}", tmp_path / f"{i}.wav")

    assert FakeVoice.loads == 1
    for i in range(3):
        with wave.open(str(tmp_path / f"{i}.wav")) as w:
            assert w.getnframes() == 100


class FakePipeline:
    """Wie kokoro.KPipeline: liefert je Satzteil (Grapheme, Laute, Audio als Float -1..1, 24 kHz)."""

    loads = 0

    def __init__(self, lang_code, repo_id=None):
        FakePipeline.loads += 1
        self.lang_code = lang_code

    def __call__(self, text, voice):
        import numpy as np

        yield text, "", np.array([0.0, 0.5, -0.5], dtype=np.float32)
        yield text, "", np.array([1.5, -1.5], dtype=np.float32)  # Übersteuerung wird begrenzt


def test_kokoro_writes_wav_without_extra_packages(tmp_path, monkeypatch):
    # Kokoro-Engine schreibt WAV mit der Standardbibliothek (kein soundfile nötig), Spanisch, Modell einmal geladen
    import sys
    import types

    FakePipeline.loads = 0
    monkeypatch.setitem(sys.modules, "kokoro", types.SimpleNamespace(KPipeline=FakePipeline))
    monkeypatch.setitem(sys.modules, "soundfile", None)  # Import von soundfile würde scheitern

    engine = tts.KokoroEngine("ef_dora")
    for i in range(2):
        engine.render("hola", tmp_path / f"{i}.wav")

    assert FakePipeline.loads == 1
    assert engine.pipe.lang_code == "e"
    with wave.open(str(tmp_path / "0.wav")) as w:
        assert (w.getnchannels(), w.getsampwidth(), w.getframerate()) == (1, 2, 24000)
        frames = w.readframes(w.getnframes())
    samples = [int.from_bytes(frames[i : i + 2], "little", signed=True) for i in range(0, len(frames), 2)]
    assert samples == [0, 16383, -16383, 32767, -32767]


def test_opus_keeps_speech_clear(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(tts.shutil, "which", lambda name: "/usr/bin/ffmpeg")
    monkeypatch.setattr(tts.subprocess, "run", lambda args, **kw: calls.append(args))
    wav = tmp_path / "a.wav"
    wav.write_bytes(b"x")

    assert tts.to_opus(wav, tmp_path / "a.opus")
    args = calls[0]
    assert args[args.index("-b:a") + 1] == "48k"
    assert args[args.index("-application") + 1] == "audio"


def test_new_audio_settings_render_again():
    # Mit neuer Opus-Einstellung bekommen alle Clips neue Dateinamen, sonst blieben die alten liegen.
    assert audio_renderer.VERSION != "v1"


def test_render_reports_what_it_will_render(client, tmp_path, settings):
    settings.AUDIO_DIR = tmp_path
    lines: list[str] = []
    audio_renderer.render(tmp_path, "dummy", only=("word",), limit=3, log=lines.append)
    assert any(line.startswith("3 von ") and "werden gerendert" in line for line in lines), lines
    assert sum("/3" in line for line in lines) == 3  # Fortschritt auch bei kleinen Mengen
