import json

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client

from apps.content.models import AudioClip, GameSlot, Word
from apps.content.services import audio


def test_login_required(db):
    assert Client().get("/api/content/clusters").status_code == 401


def test_wrong_password(db):
    get_user_model().objects.create_user("max", password="geheim")
    r = Client().post(
        "/api/auth/login", json.dumps({"username": "max", "password": "x"}), content_type="application/json"
    )
    assert r.status_code == 401


def test_import_complete(db):
    assert Word.objects.count() > 5000
    assert GameSlot.objects.filter(game_id="satzpuzzle").count() >= 10


def test_clusters(client):
    data = client.get("/api/content/clusters").json()
    assert len(data) == 18 and data[0]["id"] == "A1-K1"
    assert any(s["game"] == "artikel_swipe" and s["ready"] for s in data[0]["slots"])


def test_unknown_cluster_and_word(client):
    assert client.get("/api/content/clusters/X1-K99").status_code == 404
    assert client.get("/api/content/words/gibtsnicht").status_code == 404


def test_render_audio_dummy(client, tmp_path, settings):
    settings.AUDIO_DIR = tmp_path
    call_command("render_audio", engine="dummy", only="word", limit=5, verbosity=0)
    assert len(list(tmp_path.glob("*/*"))) == 5 and AudioClip.objects.count() == 5
    call_command("render_audio", engine="dummy", only="word", limit=5, verbosity=0)  # zweiter Lauf: nur Neues
    assert len(list(tmp_path.glob("*/*"))) == 10
    assert audio.url("word", AudioClip.objects.first().item_id).startswith("/audio/")


def test_audio_by_text(client, tmp_path, settings):
    # Aufgabe 13: Vorlesen findet den gerenderten Clip über den Text, auch ohne Clip-Adresse in der Aufgabe.
    settings.AUDIO_DIR = tmp_path
    call_command("render_audio", engine="dummy", only="word", limit=3, verbosity=0)
    clip = AudioClip.objects.first()
    word = Word.objects.get(id=clip.item_id)
    r = client.get("/api/content/audio", {"text": word.es})  # Anzeigeform, z. B. mit Hinweis in Klammern
    assert r.status_code == 200 and r.json()["url"] == f"/audio/{clip.file}"
    assert client.get("/api/content/audio", {"text": "gibt es nicht"}).json()["url"] is None
    assert client.get("/api/content/audio", {"text": "x" * 501}).status_code == 422
    assert Client().get("/api/content/audio", {"text": word.es}).status_code == 401
