"""Inhaltspakete aus packages/ importieren (Logik: services.packages und services.importer)."""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.content.services.course_check import ImportError_
from apps.content.services.importer import import_packages
from apps.content.services.packages import PackageError


class Command(BaseCommand):
    help = "Inhaltspakete aus packages/ importieren"

    def add_arguments(self, parser):
        parser.add_argument("--dir", default=str(settings.PACKAGES_DIR))

    def handle(self, *args, **opts):
        try:
            s = import_packages(opts["dir"], warn=self.stderr.write)
        except (ImportError_, PackageError) as ex:
            raise CommandError(str(ex)) from ex
        self.stdout.write(
            self.style.SUCCESS(
                f"Import fertig: {s['clusters']} Cluster, {s['words']} Wörter, {s['texts']} Texte, "
                f"{s['puzzles']} Puzzles, {s['slots']} Spiele, {s['lessons']} Lektionen"
            )
        )
