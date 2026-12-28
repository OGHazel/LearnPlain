"""Audio-Rendering (Aufgabe 11): Piper lädt die Stimme einmal, Opus in Sprachqualität, ehrliche Meldung."""

import wave

import pytest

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


def test_parallel_workers_render_the_same_clips(client, tmp_path, settings):
    # Aufgabe 15: mehrere Arbeitsprozesse teilen sich die Warteschlange, jeder lädt die Stimme einmal
    from apps.content.models import AudioClip

    one, two = tmp_path / "eins", tmp_path / "zwei"
    lines: list[str] = []
    s1 = audio_renderer.render(one, "dummy", only=("word",), limit=6)
    clips1 = dict(AudioClip.objects.values_list("item_id", "file"))
    s2 = audio_renderer.render(two, "dummy", only=("word",), limit=6, workers=2, log=lines.append)
    assert s1["rendered"] == s2["rendered"] == 6
    assert dict(AudioClip.objects.values_list("item_id", "file")) == clips1  # gleiche Hashes, gleiche Zuordnung
    assert sorted(p.name for p in two.glob("*/*")) == sorted(p.name for p in one.glob("*/*"))
    assert any("2 Prozesse" in line for line in lines), lines


def test_threads_are_split_between_workers():
    assert audio_renderer.threads_per_worker(4, cpus=16) == 4
    assert audio_renderer.threads_per_worker(3, cpus=16) == 5
    assert audio_renderer.threads_per_worker(32, cpus=16) == 1


def _run_with_deadline(fn, seconds=60):
    """Führt fn in einem Thread aus; hängt es, schlägt der Test fehl statt ewig zu warten."""
    import threading

    box: dict = {}

    def target():
        try:
            box["result"] = fn()
        except Exception as ex:  # noqa: BLE001  (der Test prüft die Ausnahme)
            box["error"] = ex

    t = threading.Thread(target=target, daemon=True)
    t.start()
    t.join(seconds)
    assert not t.is_alive(), f"render_audio hängt nach {seconds} s"
    return box


def test_workers_stop_with_an_error_when_the_voice_is_missing(client, tmp_path, settings):
    # Changes after CR 15: der Pool startete scheiternde Arbeitsprozesse endlos neu, der Lauf hing
    box = _run_with_deadline(
        lambda: audio_renderer.render(tmp_path, "piper", "gibtsnicht", only=("word",), limit=4, workers=2)
    )
    assert "error" in box, box
    assert "Arbeitsprozess" in str(box["error"])


def test_clips_finished_before_an_abort_are_still_assigned(client, tmp_path, settings, monkeypatch):
    # Changes after CR 15: bricht der Lauf ab, landen die fertigen Clips trotzdem in der App
    from apps.content.models import AudioClip
    from apps.content.services import render_worker

    real, calls = render_worker.render_file, []

    def flaky(tts, root, h, text):
        calls.append(h)
        if len(calls) == 3:
            raise KeyboardInterrupt
        return real(tts, root, h, text)

    monkeypatch.setattr(render_worker, "render_file", flaky)
    with pytest.raises(KeyboardInterrupt):  # Strg+C; ein einzelner Fehler überspringt nur den Clip
        audio_renderer.render(tmp_path, "dummy", only=("word",), limit=5)
    assert AudioClip.objects.filter(hash__in=calls[:2]).count() == 2


class HalfWrittenEngine(tts.Engine):
    """Stirbt mitten im Schreiben, wie ein Prozess, dem der Speicher ausgeht."""

    name = "halb"

    def render(self, text, out_wav):
        out_wav.write_bytes(b"RIFF" + b"\0" * 16)
        raise KeyboardInterrupt


def test_half_written_files_are_rendered_again(client, tmp_path, settings, monkeypatch):
    # Changes after CR 15: abgeschnittene Dateien galten als fertig und landeten in der App
    from apps.content.models import AudioClip

    monkeypatch.setitem(tts.ENGINES, "dummy", HalfWrittenEngine)
    with pytest.raises(KeyboardInterrupt):
        audio_renderer.render(tmp_path, "dummy", only=("word",), limit=1)
    assert not AudioClip.objects.exists()
    monkeypatch.undo()
    assert audio_renderer.render(tmp_path, "dummy", only=("word",), limit=1)["rendered"] == 1
    files = [p for p in tmp_path.glob("*/*")]
    assert len(files) == 1 and files[0].stat().st_size > 100  # auch kein Rest von vorher
    assert set(AudioClip.objects.values_list("file", flat=True)) == {f"{files[0].parent.name}/{files[0].name}"}


class PickyEngine(tts.DummyEngine):
    """Scheitert an bestimmten Texten."""

    bad: set[str] = set()

    def render(self, text, out_wav):
        if text in self.bad or "*" in self.bad:
            raise ValueError("kein Ton")
        super().render(text, out_wav)


def test_one_bad_clip_is_skipped_and_named(client, tmp_path, settings, monkeypatch, capsys):
    # Changes after CR 15: ein Text, an dem die Stimme scheitert, ließ den ganzen Lauf scheitern
    from django.core.management import call_command

    from apps.content.models import AudioClip

    settings.AUDIO_DIR = tmp_path
    monkeypatch.setitem(tts.ENGINES, "dummy", PickyEngine)
    first = [t for _, _, t in audio_renderer.targets({"word"})][:5]
    monkeypatch.setattr(PickyEngine, "bad", {first[2]})
    call_command("render_audio", engine="dummy", only="word", limit=5)
    out = capsys.readouterr()
    assert AudioClip.objects.filter(text__in=first).values("text").distinct().count() == 4
    assert first[2] in out.err and "kein Ton" in out.err


def test_worker_returns_errors_instead_of_losing_the_batch(tmp_path, monkeypatch):
    from apps.content.services import render_worker

    monkeypatch.setattr(PickyEngine, "bad", {"malo"})
    monkeypatch.setattr(render_worker, "_tts", PickyEngine("ton"))
    res = render_worker.work(str(tmp_path), [("aa1", "bueno"), ("aa2", "malo"), ("aa3", "otro")])
    assert [(h, bool(name), err) for h, name, err in res] == [
        ("aa1", True, ""),
        ("aa2", False, "ValueError: kein Ton"),
        ("aa3", True, ""),
    ]


def test_many_errors_stop_the_run(client, tmp_path, settings, monkeypatch):
    # Platte voll oder Stimme kaputt: nicht tausende Clips lang weiterscheitern
    monkeypatch.setitem(tts.ENGINES, "dummy", PickyEngine)
    monkeypatch.setattr(PickyEngine, "bad", {"*"})
    with pytest.raises(RuntimeError, match="kein Ton"):
        audio_renderer.render(tmp_path, "dummy", only=("word",), limit=200)


def test_ctrl_c_stops_parallel_run_quickly(client, tmp_path, settings):
    # Changes after CR 15: nach Strg+C renderten die Prozesse die ganze restliche Warteschlange weiter
    from apps.content.models import AudioClip

    def log(line):
        if "Clips/s" in line:  # erste Fortschrittszeile: jetzt drückt jemand Strg+C
            raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        audio_renderer.render(tmp_path, "dummy", only=("word",), limit=600, workers=2, log=log)
    files = {p.name for p in tmp_path.glob("*/*")}
    assert 60 <= len(files) < 200, len(files)  # Fortschritt kommt bei 60
    assert {f.split("/")[1] for f in AudioClip.objects.values_list("file", flat=True)} == files  # nichts verloren


@pytest.mark.parametrize("engine, says", [("piper", "WITH_PIPER=1"), ("kokoro", "--profile kokoro .* --engine kokoro")])
def test_missing_engine_says_how_to_get_it(tmp_path, settings, monkeypatch, engine, says):
    """Piper (GPL) und Kokoro sind nicht im normalen Backend-Image: Hinweis statt Traceback."""
    import sys

    from django.core.management import CommandError, call_command

    settings.VOICES_DIR, settings.AUDIO_DIR = tmp_path, tmp_path / "audio"
    (tmp_path / "es_ES-davefx-medium.onnx").write_bytes(b"x")
    for module in ("piper", "piper_tts", "kokoro"):
        monkeypatch.setitem(sys.modules, module, None)
    monkeypatch.setattr(audio_renderer, "targets", lambda only: [("word", "mesa", "la mesa")])
    with pytest.raises(CommandError, match=says):
        call_command("render_audio", engine=engine, verbosity=0)


def test_kokoro_is_the_default_engine(settings):
    assert settings.TTS_ENGINE == "kokoro"


def test_runtime_requirements_are_free_of_gpl_and_test_packages():
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "requirements.txt").read_text(encoding="utf-8").lower()
    lines = [x.split("#")[0].strip() for x in text.splitlines()]
    assert not [x for x in lines if x.startswith(("piper", "pytest", "pyyaml", "kokoro"))]
