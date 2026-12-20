"""Geheimnisse lesen: zuerst aus einer Datei, erst zuletzt aus einer Umgebungsvariable.

Reihenfolge für read_secret("POSTGRES_PASSWORD"):
  1. Datei aus der Variablen POSTGRES_PASSWORD_FILE
  2. Docker Secret /run/secrets/postgres_password
  3. Umgebungsvariable POSTGRES_PASSWORD (nur für Entwicklung und Tests)
  4. default

Im Betrieb (docker compose) kommen alle Geheimnisse als Docker Secrets aus dem Ordner
secrets/ (angelegt von scripts/setup-secrets.sh). In der .env stehen keine Passwörter.
"""

import os
from pathlib import Path

from django.core.exceptions import ImproperlyConfigured

SECRETS_DIR = Path(os.environ.get("SECRETS_DIR", "/run/secrets"))


def read_secret(name: str, default: str = "", required: bool = False) -> str:
    """required=True: ohne Datei oder Variable bricht der Start ab, statt still einen
    Standardwert zu nehmen."""
    path = os.environ.get(f"{name}_FILE")
    candidates = [Path(path)] if path else []
    candidates.append(SECRETS_DIR / name.lower())
    for p in candidates:
        try:
            value = p.read_text(encoding="utf-8").strip()
        except (FileNotFoundError, IsADirectoryError, PermissionError):
            continue
        if value:
            return value
    value = os.environ.get(name, "")
    if value:
        return value
    if required:
        raise ImproperlyConfigured(
            f"Geheimnis {name} fehlt: scripts/setup-secrets.sh ausführen (legt secrets/{name.lower()} an)."
        )
    return default
