"""Sicherheit: Argon2-Hashes, Admin ohne Passwort in der Umgebung, Geheimnisse aus Dateien."""
import json
import re

import pytest
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import connection
from django.test import Client

from config.secrets import read_secret

User = get_user_model()


def stored_hash(username):
    with connection.cursor() as cur:
        cur.execute("SELECT password FROM auth_user WHERE username = %s", [username])
        return cur.fetchone()[0]


def test_passwords_are_argon2_in_postgres(db):
    User.objects.create_user("eva", password="ein-langes-passwort")
    h = stored_hash("eva")
    assert h.startswith("argon2$argon2id$")
    assert "ein-langes-passwort" not in h


def test_old_pbkdf2_hash_is_upgraded_on_login(db):
    from django.contrib.auth.hashers import make_password
    u = User.objects.create(username="alt", password=make_password("altes-passwort-123", hasher="pbkdf2_sha256"))
    assert stored_hash("alt").startswith("pbkdf2_sha256$")
    c = Client()
    c.get("/api/auth/csrf")
    r = c.post("/api/auth/login", json.dumps({"username": "alt", "password": "altes-passwort-123"}),
               content_type="application/json", HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value)
    assert r.status_code == 200
    assert stored_hash(u.username).startswith("argon2$")


def test_admin_bootstrap_without_password(db, monkeypatch, capsys):
    monkeypatch.setenv("APP_USER", "chefin")
    monkeypatch.setenv("APP_PASSWORD", "darf-nicht-benutzt-werden")
    call_command("ensure_user")
    admin = User.objects.get(username="chefin")
    assert admin.is_superuser and admin.is_staff
    assert not admin.has_usable_password()
    assert not admin.check_password("darf-nicht-benutzt-werden")
    out = capsys.readouterr().out
    uid, token = re.search(r"uid=([\w-]+)&token=([\w-]+)", out).groups()

    c = Client()
    c.get("/api/auth/csrf")
    hdr = {"HTTP_X_CSRFTOKEN": c.cookies["csrftoken"].value}
    r = c.post("/api/auth/set-password", json.dumps({"uid": uid, "token": token, "password": "mein-admin-pw-2026"}),
               content_type="application/json", **hdr)
    assert r.status_code == 200, r.content
    admin.refresh_from_db()
    assert admin.check_password("mein-admin-pw-2026")
    assert stored_hash("chefin").startswith("argon2$")

    # Link ist verbraucht, und ein eingerichteter Admin bekommt beim Neustart keinen neuen
    r = c.post("/api/auth/set-password", json.dumps({"uid": uid, "token": token, "password": "noch-ein-pw-2026"}),
               content_type="application/json", **hdr)
    assert r.status_code >= 400
    call_command("ensure_user")
    assert "uid=" not in capsys.readouterr().out
    call_command("ensure_user", link=True)
    assert "uid=" in capsys.readouterr().out


def test_admin_link_repeats_until_password_set(db, monkeypatch, capsys):
    monkeypatch.setenv("APP_USER", "chefin")
    call_command("ensure_user")
    call_command("ensure_user")
    assert capsys.readouterr().out.count("uid=") == 2
    assert User.objects.filter(username="chefin").count() == 1


def test_secret_from_file_wins(tmp_path, monkeypatch):
    f = tmp_path / "pw"
    f.write_text("aus-der-datei\n")
    monkeypatch.setenv("POSTGRES_PASSWORD", "aus-der-env")
    monkeypatch.setenv("POSTGRES_PASSWORD_FILE", str(f))
    assert read_secret("POSTGRES_PASSWORD") == "aus-der-datei"


def test_secret_from_docker_secrets_dir(tmp_path, monkeypatch):
    import config.secrets as s
    (tmp_path / "django_secret_key").write_text("k" * 50)
    monkeypatch.setattr(s, "SECRETS_DIR", tmp_path)
    monkeypatch.delenv("DJANGO_SECRET_KEY", raising=False)
    assert s.read_secret("DJANGO_SECRET_KEY") == "k" * 50
    assert s.read_secret("EMAIL_HOST_PASSWORD", "leer") == "leer"
