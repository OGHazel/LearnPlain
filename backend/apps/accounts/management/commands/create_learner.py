"""Lernenden-Konto direkt in der Datenbank anlegen.

    python manage.py create_learner anna --email anna@example.org --invite
    python manage.py create_learner tom --password 'ein-langes-passwort'
"""
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.services import invitations


class Command(BaseCommand):
    help = "Lernenden-Konto anlegen (ohne Admin-Rechte)"

    def add_arguments(self, p):
        p.add_argument("username")
        p.add_argument("--email", default="")
        p.add_argument("--password", default=None)
        p.add_argument("--invite", action="store_true", help="Link zum Passwortsetzen schicken bzw. ausgeben")

    def handle(self, *a, **o):
        User = get_user_model()
        if User.objects.filter(username=o["username"]).exists():
            raise CommandError("Benutzername gibt es schon")
        user = User(username=o["username"], email=o["email"])
        if o["password"]:
            validate_password(o["password"], user)
            user.set_password(o["password"])
        else:
            user.set_unusable_password()
        user.save()
        self.stdout.write(self.style.SUCCESS(f"Konto {user.username} angelegt"))
        if o["invite"] or not o["password"]:
            link = invitations.send_invite(user)
            self.stdout.write(f"Link zum Passwortsetzen: {link}")
