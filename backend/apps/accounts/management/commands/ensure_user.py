"""Legt beim Start das Admin-Konto an, falls es fehlt, und zwar OHNE Passwort.

Das Passwort setzt der Admin selbst über einen Einmal-Link, der ins Log geschrieben wird:
    docker compose logs backend | grep -A2 Einladungslink
Der Link gilt 1 Stunde und wird ungültig, sobald das Passwort gesetzt ist. Solange der Admin
noch kein Passwort hat, steht bei jedem Start ein frischer Link im Log.
Neuen Link erzwingen (z. B. Passwort vergessen):
    docker compose exec backend python manage.py ensure_user --link
"""

import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.services import invitations


class Command(BaseCommand):
    help = "Admin-Konto ohne Passwort anlegen und Einmal-Link zum Passwortsetzen ausgeben"

    def add_arguments(self, parser):
        parser.add_argument(
            "--link", action="store_true", help="Auch dann einen Link ausgeben, wenn schon ein Passwort gesetzt ist"
        )

    def handle(self, *args, link=False, **opts):
        name = os.environ.get("APP_USER") or "admin"
        email = os.environ.get("APP_ADMIN_EMAIL", "")
        User = get_user_model()
        user = User.objects.filter(username=name).first()
        if user is None:
            user = User(username=name, email=email, is_staff=True, is_superuser=True)
            user.set_unusable_password()
            user.save()
            self.stdout.write(self.style.SUCCESS(f"Admin-Konto {name} angelegt (noch ohne Passwort)"))
        elif not user.is_superuser:
            raise CommandError(f"{name} ist kein Admin-Konto. APP_USER auf einen anderen Namen setzen.")
        elif user.has_usable_password() and not link:
            self.stdout.write(f"Admin-Konto {name} ist eingerichtet")
            return
        self.stdout.write(
            "\n==== Einladungslink für das Admin-Konto ====\n"
            f"{invitations.password_link(user)}\n"
            f"Benutzername: {name}. Gilt 1 Stunde und nur bis das Passwort gesetzt ist.\n"
            "============================================\n"
        )
