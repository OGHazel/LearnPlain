"""Konten: keine Selbstregistrierung, Einladung per Mail, Link nur einmal gültig, Admin nur für Staff."""

import json
import re

import pytest
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.management import call_command
from django.test import Client

User = get_user_model()


def post(c, url, data):
    return c.post(url, json.dumps(data), content_type="application/json")


@pytest.fixture
def admin_client(db, settings):
    settings.SMTP_CONFIGURED = True
    User.objects.create_superuser("chef", password="ein-sicheres-pw-123")
    c = Client()
    c.login(username="chef", password="ein-sicheres-pw-123")
    return c


def link_parts(text):
    m = re.search(r"uid=([\w-]+)&token=([\w-]+)", text)
    return m.group(1), m.group(2)


def test_no_signup_endpoint(db):
    assert Client().post("/api/auth/register", "{}", content_type="application/json").status_code in (404, 405)


def test_admin_invite_flow(admin_client):
    r = admin_client.post(
        "/admin/auth/user/add/",
        {"username": "anna", "email": "anna@example.org", "first_name": "Anna", "send_invite": "on"},
    )
    assert r.status_code == 302, r.content[:500]
    anna = User.objects.get(username="anna")
    assert not anna.has_usable_password() and not anna.is_staff
    assert len(mail.outbox) == 1 and mail.outbox[0].to == ["anna@example.org"]
    uid, token = link_parts(mail.outbox[0].body)

    c = Client()
    assert post(c, "/api/auth/check-token", {"uid": uid, "token": token}).json()["valid"]
    bad = post(c, "/api/auth/set-password", {"uid": uid, "token": token, "password": "123"})
    assert bad.status_code == 400
    ok = post(c, "/api/auth/set-password", {"uid": uid, "token": token, "password": "mi-contraseña-larga"})
    assert ok.status_code == 200 and c.get("/api/auth/me").json() == {"username": "anna", "is_staff": False}
    # Link ist verbraucht
    again = post(Client(), "/api/auth/set-password", {"uid": uid, "token": token, "password": "otra-contraseña-larga"})
    assert again.status_code == 400
    # Lernende kommen nicht in den Admin
    assert c.get("/admin/").status_code == 302


def test_admin_action_resends(admin_client):
    u = User.objects.create_user("tom", email="tom@example.org", password="alt-passwort-123")
    admin_client.post("/admin/auth/user/", {"action": "einladen", "_selected_action": [u.pk]})
    assert len(mail.outbox) == 1 and "Neues Passwort" in mail.outbox[0].subject


def test_create_learner_command(db, capsys):
    call_command("create_learner", "lisa", email="lisa@example.org", invite=True)
    assert "konto/passwort?uid=" in capsys.readouterr().out
    assert len(mail.outbox) == 1
    assert not User.objects.get(username="lisa").is_staff


def test_smtp_settings_reach_the_mail_backend(settings):
    from config.mail import mailers

    settings.MAILERS = mailers("smtp.example.org", 465, "ich", "geheim", tls=False, ssl=True)
    m = mail.mailers["default"]
    assert (m.host, m.port, m.username, m.password, m.timeout) == ("smtp.example.org", 465, "ich", "geheim", 15)
    assert m.use_ssl is True and m.use_tls is False


def test_without_smtp_mails_go_to_the_log(settings):
    from config.mail import mailers

    settings.MAILERS = mailers("", 587, "", "", tls=True, ssl=False)
    assert type(mail.mailers["default"]).__module__ == "django.core.mail.backends.console"
