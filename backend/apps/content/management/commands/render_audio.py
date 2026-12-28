"""Audio für alle Inhalte vorab rendern (Logik: services.audio_renderer).

python manage.py render_audio                  # alles mit TTS_ENGINE aus der .env
python manage.py render_audio --only word      # nur Wörter
python manage.py render_audio --engine dummy   # Testtöne statt Sprache
python manage.py render_audio --workers 4      # 4 Prozesse parallel, Kerne werden aufgeteilt
"""

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.content.services.audio_renderer import KINDS, render
from apps.content.services.tts import ENGINES, EngineMissing, check


class Command(BaseCommand):
    help = "Audio für alle Inhalte vorab rendern (Warteschlange, einmal durch)"

    def add_arguments(self, parser):
        parser.add_argument("--engine", default=settings.TTS_ENGINE, choices=sorted(ENGINES))
        parser.add_argument("--voice", default=None)
        parser.add_argument("--only", default=",".join(KINDS))
        parser.add_argument("--limit", type=int, default=0, help="höchstens so viele neue Clips (zum Testen)")
        parser.add_argument("--workers", type=int, default=1, help="parallele Prozesse (je einmal die Stimme im RAM)")

    def handle(self, *args, **o):
        # Stimme gleich prüfen: Aus parallelen Prozessen käme nur „Arbeitsprozess abgestürzt“ an
        try:
            check(o["engine"])
        except EngineMissing as ex:
            raise CommandError(str(ex)) from ex
        s = render(
            settings.AUDIO_DIR,
            o["engine"],
            o["voice"],
            o["only"].split(","),
            o["limit"],
            log=self.stdout.write,
            workers=o["workers"],
        )
        self.stdout.write(
            self.style.SUCCESS(
                f"Fertig: {s['rendered']} neu gerendert in {s['seconds']} s, {s['assigned']} Clips zugeordnet"
            )
        )
        if s["failed"]:
            self.stderr.write(f"{len(s['failed'])} Clips übersprungen (dort liest der Browser vor):")
            for line in s["failed"]:
                self.stderr.write(f"  {line}")
