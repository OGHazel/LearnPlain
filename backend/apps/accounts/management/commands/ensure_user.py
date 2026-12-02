"""Legt das Admin-Konto aus APP_USER/APP_PASSWORD an, falls es fehlt. Weitere Konten: Admin-Oberfläche oder create_learner."""
import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Admin-Konto anlegen (aus APP_USER / APP_PASSWORD)"

    def handle(self, *args, **opts):
        name, pw = os.environ.get("APP_USER"), os.environ.get("APP_PASSWORD")
        if not name or not pw:
            self.stdout.write("APP_USER/APP_PASSWORD nicht gesetzt, nichts zu tun")
            return
        User = get_user_model()
        if User.objects.filter(username=name).exists():
            self.stdout.write(f"Benutzer {name} existiert schon")
            return
        User.objects.create_superuser(name, password=pw)
        self.stdout.write(self.style.SUCCESS(f"Admin-Konto {name} angelegt"))
