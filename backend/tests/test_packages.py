"""Inhaltspakete (Aufgabe 18): Jeder Ordner unter packages/ mit paket.toml ist ein Paket. Fremde Pakete dürfen kaputt
sein; dann sagt die App verständlich, was in welcher Datei fehlt, und behält ihre bisherigen Inhalte."""

import json
import shutil

import pytest
from django.conf import settings
from django.core.management import CommandError, call_command

from apps.content.models import Cluster, ContentImport, Lesson, Word
from apps.content.services import course_check, importer, packages

GOOD = {
    "format": 1,
    "id": "demo",
    "kind": "course",
    "title": "Demo",
    "version": "0.1.0",
    "license": "CC0-1.0",
    "authors": ["Jemand"],
}


def toml(v):
    if isinstance(v, list):
        return "[" + ", ".join(toml(x) for x in v) + "]"
    return str(v) if isinstance(v, int) else f'"{v}"'


def package(root, folder="demo", drop=(), raw=None, **over):
    d = root / folder
    d.mkdir(parents=True)
    data = {k: v for k, v in {**GOOD, **over}.items() if k not in drop}
    (d / "paket.toml").write_text(raw or "\n".join(f"{k} = {toml(v)}" for k, v in data.items()), encoding="utf-8")
    return d


def test_the_spanish_course_is_a_package():
    found = packages.discover(settings.PACKAGES_DIR)
    assert [(p.id, p.kind, p.license) for p in found] == [("spanisch", "course", "CC-BY-4.0")]
    assert (found[0].path / "clusters.json").exists() and (found[0].path / "LICENSE").exists()


def test_other_files_and_hidden_folders_are_ignored(tmp_path):
    package(tmp_path)
    (tmp_path / "README.md").write_text("x")
    (tmp_path / ".git").mkdir()
    (tmp_path / "__pycache__").mkdir()
    assert [p.id for p in packages.discover(tmp_path)] == ["demo"]


@pytest.mark.parametrize(
    "over, says",
    [
        ({"drop": ["license"]}, "license"),
        ({"title": ""}, "title"),
        ({"title": 5}, "title"),
        ({"authors": []}, "authors"),
        ({"authors": [1]}, "authors"),
        ({"id": "../böse"}, "id"),
        ({"version": "neu"}, "version"),
        ({"kind": "raumschiff"}, "raumschiff"),
        ({"format": 2}, "Format 2"),
        ({"format": "1"}, "format"),
        ({"raw": "title = "}, "kein gültiges TOML"),
        ({"raw": "id = 1\nx"}, "kein gültiges TOML"),
    ],
)
def test_broken_manifest_names_file_and_reason(tmp_path, over, says):
    package(tmp_path, **over)
    with pytest.raises(packages.PackageError) as ex:
        packages.discover(tmp_path)
    assert "demo" in str(ex.value) and "paket.toml" in str(ex.value) and says in str(ex.value)


def test_manifest_with_wrong_encoding_is_a_clear_error(tmp_path):
    d = package(tmp_path)
    (d / "paket.toml").write_bytes('title = "Übung"'.encode("latin-1"))
    with pytest.raises(packages.PackageError, match="UTF-8"):
        packages.discover(tmp_path)


def test_folder_without_manifest_is_reported(tmp_path):
    (tmp_path / "vergessen").mkdir()
    with pytest.raises(packages.PackageError, match="vergessen.*paket.toml"):
        packages.discover(tmp_path)


def test_same_id_twice_is_reported(tmp_path):
    package(tmp_path, "eins")
    package(tmp_path, "zwei")
    with pytest.raises(packages.PackageError, match="eins.*zwei"):
        packages.discover(tmp_path)


def test_exactly_one_course(tmp_path):
    with pytest.raises(packages.PackageError, match="Kein Kurs"):
        packages.course(tmp_path / "fehlt")
    package(tmp_path, "eins", id="eins")
    assert packages.course(tmp_path).id == "eins"
    package(tmp_path, "zwei", id="zwei")
    with pytest.raises(packages.PackageError, match="eins, zwei"):
        packages.course(tmp_path)


def test_import_remembers_package_and_version(db):
    call_command("import_content", verbosity=0)
    stats = ContentImport.objects.latest("id").stats
    assert stats["package"] == "spanisch" and stats["package_version"] == "1.0.0"


def test_broken_content_file_keeps_the_old_content(db, tmp_path):
    before = Word.objects.count()
    src = packages.course(settings.PACKAGES_DIR).path
    dst = tmp_path / "kaputt"
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("tools", "*.yaml", "*.txt"))
    (dst / "A2-K5" / "words.json").write_text("[{", encoding="utf-8")
    with pytest.raises(CommandError, match=r"words\.json.*Zeile 1"):
        call_command("import_content", dir=str(tmp_path), verbosity=0)
    assert Word.objects.count() == before > 1000


def test_missing_course_files_are_reported(db, tmp_path):
    package(tmp_path)
    with pytest.raises(course_check.ImportError_, match="clusters.json"):
        importer.import_packages(tmp_path)


def test_a_broken_package_does_not_stop_the_app(tmp_path):
    """Der Import läuft bei jedem Start. Scheitert er, startet die App mit den bisherigen Inhalten."""
    import os
    import subprocess

    log = tmp_path / "log"
    for name, body in {
        "python": f'echo "python $*" >> {log}\n[ "$2" != import_content ]',
        "gunicorn": f'echo "gunicorn" >> {log}',
    }.items():
        (tmp_path / name).write_text(f"#!/bin/sh\n{body}\n")
        (tmp_path / name).chmod(0o755)
    env = {**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"}
    r = subprocess.run(["sh", str(settings.BASE_DIR / "entrypoint.sh")], env=env, capture_output=True, text=True)
    steps = log.read_text().splitlines()
    assert r.returncode == 0 and steps[-1] == "gunicorn" and "python manage.py ensure_user" in steps
    assert "bisherigen Inhalten" in r.stderr


# ---------- kaputte Inhalte ----------


@pytest.fixture
def course(tmp_path):
    dst = tmp_path / "kurs"
    skip = shutil.ignore_patterns("tools", "*.yaml", "*.txt")
    shutil.copytree(settings.PACKAGES_DIR / "spanisch", dst, ignore=skip)
    return dst


def edit(path, change):
    data = json.loads(path.read_text(encoding="utf-8"))
    change(data)
    path.write_text(json.dumps(data), encoding="utf-8")


def refused(root):
    """Import scheitert mit einer Meldung, und alle Inhalte sind noch da."""
    before = (Word.objects.count(), Lesson.objects.count(), Cluster.objects.count())
    with pytest.raises(CommandError) as ex:
        call_command("import_content", dir=str(root.parent), verbosity=0)
    assert (Word.objects.count(), Lesson.objects.count(), Cluster.objects.count()) == before and min(before) > 10
    return str(ex.value)


@pytest.mark.parametrize(
    "file, text, says",
    [
        ("clusters.json", '{"clusters": []}', "leer"),
        ("clusters.json", "[]", "clusters"),
        ("A1-K1/words.json", "{}", "Liste"),
        ("A1-K1/words.json", '["mesa"]', "Eintrag 1"),
        ("A1-K1/lessons.json", '{"lessons": {}}', "Liste"),
        ("games.json", "{}", "games"),
        ("games/A1-K1.json", "[]", "slots"),
        ("placement.json", "{}", "items"),
        ("forms.json", "[]", "forms.json"),
        ("forms.json", '{"mesa": []}', "mesa"),
    ],
)
def test_wrong_shape_never_empties_the_app(db, course, file, text, says):
    """Regression (Review): Ein Kurs ohne Cluster löschte alle 5.653 Wörter und meldete „fertig“."""
    (course / file).write_text(text, encoding="utf-8")
    msg = refused(course)
    assert file.split("/")[-1] in msg and says in msg


@pytest.mark.parametrize("what", ["words", "lessons"])
def test_a_course_needs_words_and_lessons(db, course, what):
    for f in course.glob(f"*/{what}.json"):
        f.unlink()
    assert "keine" in refused(course)


@pytest.mark.parametrize(
    "file, change, says",
    [
        ("A1-K1/words.json", lambda d: d[2].pop("es"), "es fehlt"),
        ("A1-K1/words.json", lambda d: d[2].update(es=5), "es"),
        ("A1-K1/words.json", lambda d: d[2].update(de="Tisch"), "de"),
        ("A1-K1/words.json", lambda d: d[2].update(ex=["nur eins"]), "ex"),
        ("A1-K1/words.json", lambda d: d[2].update(id="x" * 200), "80 Zeichen"),
        ("A1-K1/words.json", lambda d: d[2].update(es="a\0b"), "Nullzeichen"),
        ("A1-K1/words.json", lambda d: d.append(dict(d[2])), "doppelt"),
        ("A1-K2/words.json", lambda d: d[2].update(id="mesa_nr1_doppelt"), None),
        ("A1-K1/lessons.json", lambda d: d["lessons"][0].pop("title"), "title fehlt"),
        ("A1-K1/scenarios.json", lambda d: d["scenarios"][0].pop("id"), "id fehlt"),
        ("A1-K1/texts.json", lambda d: d["texts"][0].pop("id"), "id fehlt"),
        ("B2-K13/puzzles.json", lambda d: d["items"][0].pop("de"), "de fehlt"),
        ("clusters.json", lambda d: d["clusters"][0].update(level="Anfänger"), "2 Zeichen"),
        ("clusters.json", lambda d: d["clusters"][0].update(id="../A1"), "id"),
        ("games.json", lambda d: d["games"][0].pop("skill"), "skill fehlt"),
        ("games/A1-K1.json", lambda d: d["slots"][0].update(game="gibtsnicht"), "gibtsnicht"),
    ],
)
def test_broken_entries_are_named(db, course, file, change, says):
    """Regression (Review): Statt Datei und Eintrag kam „KeyError: 'es'“."""
    edit(course / file, change)
    if says is None:  # eine neue ID ist erlaubt
        call_command("import_content", dir=str(course.parent), verbosity=0)
        call_command("import_content", verbosity=0)
        return
    msg = refused(course)
    assert file in msg and "Eintrag" in msg and says in msg


def test_same_word_in_two_clusters_names_both(db, course):
    words = json.loads((course / "A1-K1/words.json").read_text(encoding="utf-8"))
    edit(course / "A1-K2/words.json", lambda d: d.append(words[0]))
    msg = refused(course)
    assert words[0]["id"] in msg and "A1-K1" in msg and "A1-K2" in msg


def test_wrong_encoding_in_content_is_reported(db, course):
    (course / "A1-K1/words.json").write_bytes('[{"es": "niño"}]'.encode("latin-1"))
    assert "UTF-8" in refused(course)
