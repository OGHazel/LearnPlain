"""Versionierung: eine Version in Backend, Frontend und CHANGELOG, abrufbar ohne Anmeldung."""

import re
from pathlib import Path

from django.test import Client

from config.version import VERSION

ROOT = Path(__file__).resolve().parents[2]


def test_backend_frontend_and_changelog_agree():
    front = re.search(r'APP_VERSION = "([^"]+)"', (ROOT / "frontend/models/version.ts").read_text(encoding="utf-8"))
    newest = re.search(r"^## (\S+)", (ROOT / "CHANGELOG.md").read_text(encoding="utf-8"), re.M)
    assert re.fullmatch(r"\d+\.\d+\.\d+", VERSION)
    assert front and newest and front[1] == newest[1] == VERSION


def test_version_endpoint(db):
    body = Client().get("/api/version").json()
    assert body["version"] == VERSION and body["content"].startswith("20")


def test_version_without_content(db):
    from apps.content.models import ContentImport

    ContentImport.objects.all().delete()
    assert Client().get("/api/version").json() == {"version": VERSION, "content": None}
