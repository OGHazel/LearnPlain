"""Inhalte aus dem content-Ordner importieren (Logik: services.importer)."""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.content.services.importer import ImportError_, import_all


class Command(BaseCommand):
    help = "Inhalte aus dem content-Ordner importieren"

    def add_arguments(self, parser):
        parser.add_argument("--dir", default=str(settings.CONTENT_DIR))

    def handle(self, *args, **opts):
        try:
            s = import_all(opts["dir"], warn=self.stderr.write)
        except ImportError_ as ex:
            raise CommandError(str(ex)) from ex
        self.stdout.write(
            self.style.SUCCESS(
                f"Import fertig: {s['clusters']} Cluster, {s['words']} Wörter, {s['texts']} Texte, "
                f"{s['puzzles']} Puzzles, {s['slots']} Spiele, {s['lessons']} Lektionen"
            )
        )
