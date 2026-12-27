"""Gemeinsame Fixtures: echte Postgres-Testdatenbank mit dem echten content-Ordner."""

import json

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.test import Client


@pytest.fixture(scope="session")
def django_db_setup(django_db_setup, django_db_blocker):
    with django_db_blocker.unblock():
        call_command("createcachetable", verbosity=0)
        call_command("import_content", dir=str(settings.BASE_DIR.parent / "content"), verbosity=0)


def post(c, url, data=None):
    return c.post(url, json.dumps(data or {}), content_type="application/json")


@pytest.fixture
def client(db):
    """Angemeldete Lernende mit CSRF-Prüfung wie im Browser."""
    get_user_model().objects.create_user("max", password="geheim")
    c = Client(enforce_csrf_checks=True)
    c.get("/api/auth/csrf")
    assert post(c, "/api/auth/login", {"username": "max", "password": "geheim"}).status_code == 200
    c.defaults["HTTP_X_CSRFTOKEN"] = c.cookies["csrftoken"].value
    return c


def run_placement(c, decide, mode="quick"):
    """Einstufung Frage für Frage spielen. decide(Frage mit Lösung, wievielte ihrer Lektion ab 0) sagt
    True (richtig), False (falsch) oder None (weiß ich nicht). Gibt (Antwort des Servers, Fragen) zurück."""
    from apps.content.services import catalog

    sol = {it["id"]: it for it in catalog.placement()}
    answers: dict[str, int | None] = {}
    asked: list[dict] = []
    while True:
        r = post(c, "/api/learning/placement/next", {"mode": mode, "answers": answers})
        assert r.status_code == 200, r.content
        q = r.json()["question"]
        if q is None:
            return post(c, "/api/learning/placement", {"mode": mode, "answers": answers}), asked
        it = sol[q["id"]]
        asked.append(it)
        k = q["o"].index(it["o"][it["a"]])
        verdict = decide(it, sum(x["lesson"] == it["lesson"] for x in asked) - 1)
        answers[q["id"]] = None if verdict is None else k if verdict else (k + 1) % len(q["o"])


def pytest_sessionfinish(session, exitstatus):
    """Pflicht-Tests: Ein übersprungener Test ist ein Fehlschlag. Sonst wird unbemerkt grün,
    was gar nicht geprüft hat (z. B. fehlende Abhängigkeit, vergessenes skip)."""
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    skipped = len(reporter.stats.get("skipped", [])) if reporter else 0
    if skipped and exitstatus == 0:
        if reporter:
            reporter.write_line(
                f"FEHLER: {skipped} Test(s) übersprungen – Pflicht-Tests dürfen nicht überspringen.", red=True
            )
        session.exitstatus = 1
