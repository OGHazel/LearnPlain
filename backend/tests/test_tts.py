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
