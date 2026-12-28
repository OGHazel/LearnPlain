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
    r = c.post(
        "/api/auth/login",
        json.dumps({"username": "alt", "password": "altes-passwort-123"}),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value,
    )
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
    r = c.post(
        "/api/auth/set-password",
        json.dumps({"uid": uid, "token": token, "password": "mein-admin-pw-2026"}),
        content_type="application/json",
        **hdr,
    )
    assert r.status_code == 200, r.content
    admin.refresh_from_db()
    assert admin.check_password("mein-admin-pw-2026")
    assert stored_hash("chefin").startswith("argon2$")

    # Link ist verbraucht, und ein eingerichteter Admin bekommt beim Neustart keinen neuen
    r = c.post(
        "/api/auth/set-password",
        json.dumps({"uid": uid, "token": token, "password": "noch-ein-pw-2026"}),
        content_type="application/json",
        **hdr,
    )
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


def login(c, username, password):
    if "csrftoken" not in c.cookies:
        c.get("/api/auth/csrf")
    return c.post(
        "/api/auth/login",
        json.dumps({"username": username, "password": password}),
        content_type="application/json",
        HTTP_X_CSRFTOKEN=c.cookies["csrftoken"].value,
    )


def test_login_locked_after_five_failures(db):
    User.objects.create_user("tom", password="richtiges-passwort-1")
    c = Client()
    for _ in range(5):
        assert login(c, "tom", "falsch").status_code == 401
    # auch das richtige Passwort hilft während der Sperre nicht
    assert login(c, "tom", "richtiges-passwort-1").status_code == 429
    assert login(c, "TOM ", "falsch").status_code == 429


def test_successful_login_resets_counter(db):
    User.objects.create_user("ina", password="richtiges-passwort-1")
    c = Client()
    for _ in range(4):
        login(c, "ina", "falsch")
    assert login(c, "ina", "richtiges-passwort-1").status_code == 200
    for _ in range(4):
        assert login(c, "ina", "falsch").status_code == 401


def test_admin_link_expires_after_one_hour(db, monkeypatch, capsys):
    from apps.accounts.services import invitations

    monkeypatch.setenv("APP_USER", "chefin")
    call_command("ensure_user")
    uid, token = re.search(r"uid=([\w-]+)&token=([\w-]+)", capsys.readouterr().out).groups()
    assert invitations.user_from_token(uid, token) is not None
    gen = invitations.admin_token_generator
    later = gen._now() + __import__("datetime").timedelta(minutes=61)
    monkeypatch.setattr(type(gen), "_now", lambda self: later)
    assert invitations.user_from_token(uid, token) is None


def test_learner_link_still_valid_after_one_hour(db, monkeypatch):
    import datetime
    from apps.accounts.services import invitations

    u = User.objects.create(username="lea")
    u.set_unusable_password()
    u.save()
    uid, token = re.search(r"uid=([\w-]+)&token=([\w-]+)", invitations.password_link(u)).groups()
    gen = invitations.default_token_generator
    later = gen._now() + datetime.timedelta(days=2)
    monkeypatch.setattr(type(gen), "_now", lambda self: later)
    assert invitations.user_from_token(uid, token) is not None


def test_ensure_user_refuses_learner_account(db, monkeypatch):
    from django.core.management.base import CommandError

    User.objects.create_user("admin", password="lernenden-passwort-1")
    monkeypatch.setenv("APP_USER", "admin")
    with pytest.raises(CommandError):
        call_command("ensure_user", link=True)


def test_create_learner_asks_password_hidden(db, monkeypatch):
    answers = iter(["ein-langes-passwort-7", "ein-langes-passwort-7"])
    monkeypatch.setattr("apps.accounts.management.commands.create_learner.getpass", lambda prompt="": next(answers))
    call_command("create_learner", "pia", set_password=True)
    assert User.objects.get(username="pia").check_password("ein-langes-passwort-7")
    assert stored_hash("pia").startswith("argon2$")


def test_required_secret_missing_raises(tmp_path, monkeypatch):
    import config.secrets as s
    from django.core.exceptions import ImproperlyConfigured

    monkeypatch.setattr(s, "SECRETS_DIR", tmp_path)
    monkeypatch.delenv("POSTGRES_PASSWORD", raising=False)
    monkeypatch.delenv("POSTGRES_PASSWORD_FILE", raising=False)
    with pytest.raises(ImproperlyConfigured):
        s.read_secret("POSTGRES_PASSWORD", "lernapp", required=True)
    (tmp_path / "postgres_password").write_text("")  # leere Datei zählt nicht
    with pytest.raises(ImproperlyConfigured):
        s.read_secret("POSTGRES_PASSWORD", "lernapp", required=True)


@pytest.mark.parametrize("key,ok", [(None, False), ("zu-kurz", False), ("x" * 50, True)])
def test_production_start_needs_secrets(tmp_path, key, ok):
    import os
    import subprocess
    import sys

    env = {k: v for k, v in os.environ.items() if not k.startswith(("DJANGO_SECRET_KEY", "POSTGRES_PASSWORD"))}
    env.update(DJANGO_DEBUG="0", SECRETS_DIR=str(tmp_path), DJANGO_SETTINGS_MODULE="config.settings")
    (tmp_path / "postgres_password").write_text("db-pw")
    if key:
        (tmp_path / "django_secret_key").write_text(key)
    r = subprocess.run(
        [sys.executable, "-c", "import django; django.setup()"],
        env=env,
        capture_output=True,
        text=True,
        cwd=os.path.dirname(os.path.dirname(__file__)),
    )
    assert (r.returncode == 0) == ok, r.stderr[-500:]


def test_admin_login_page_is_locked_too(db):
    User.objects.create_superuser("boss", password="richtiges-admin-pw-1")
    c = Client()
    for _ in range(5):
        c.post("/admin/login/", {"username": "boss", "password": "falsch", "next": "/admin/"})
    r = c.post("/admin/login/", {"username": "boss", "password": "richtiges-admin-pw-1", "next": "/admin/"})
    assert r.status_code == 200  # Formular erneut, keine Weiterleitung in den Admin
    assert "_auth_user_id" not in c.session


def test_lockout_works_for_names_with_spaces_and_umlauts(db):
    from apps.accounts.services import lockout

    for name in ("Jörg Müller", "x" * 5000, ""):
        for _ in range(lockout.MAX_FAILS):
            lockout.record_failure(name)
        assert lockout.is_locked(f" {name.upper()} ")
        lockout.clear(name)
        assert not lockout.is_locked(name)


@pytest.mark.parametrize("bad", ["\\u0000", "\\ud800", "a\\u0000b"])
def test_unstorable_characters_are_a_clean_rejection(client, bad):
    """Regression (Review): Nullzeichen und halbe Unicode-Zeichen kann PostgreSQL nicht speichern, es kam ein 500."""
    client.raise_request_exception = False
    for url, body in {
        "/api/auth/login": f'{{"username": "{bad}", "password": "x"}}',
        "/api/auth/login ": f'{{"username": "max", "password": "{bad}"}}',
        "/api/learning/taps": f'{{"form": "{bad}"}}',
        "/api/learning/placement/next": f'{{"mode": "quick", "answers": {{"{bad}": 1}}}}',
    }.items():
        r = client.post(url.strip(), body, content_type="application/json")
        assert r.status_code == 400, (url, r.status_code)
    for url in ("/api/learning/vocab?q=%00", "/api/content/words?q=ab%00", "/api/content/lookup?form=%00"):
        assert client.get(url).status_code == 400, url


def test_normal_unicode_still_works(client):
    r = client.post("/api/learning/taps", '{"form": "\\ud83c\\udf31 ni\\u00f1o"}', content_type="application/json")
    assert r.status_code not in (400, 500)
