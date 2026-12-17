"""Audio für alle Inhalte vorab rendern (Logik: services.audio_renderer).

python manage.py render_audio                  # alles mit TTS_ENGINE aus der .env
python manage.py render_audio --only word      # nur Wörter
python manage.py render_audio --engine dummy   # Testtöne statt Sprache
"""

from django.conf import settings
from django.core.management.base import BaseCommand

from apps.content.services.audio_renderer import KINDS, render
from apps.content.services.tts import ENGINES


class Command(BaseCommand):
    help = "Audio für alle Inhalte vorab rendern (Warteschlange, einmal durch)"

    def add_arguments(self, parser):
        parser.add_argument("--engine", default=settings.TTS_ENGINE, choices=sorted(ENGINES))
        parser.add_argument("--voice", default=None)
        parser.add_argument("--only", default=",".join(KINDS))
        parser.add_argument("--limit", type=int, default=0, help="höchstens so viele neue Clips (zum Testen)")

    def handle(self, *args, **o):
        s = render(settings.AUDIO_DIR, o["engine"], o["voice"], o["only"].split(","), o["limit"], log=self.stdout.write)
        self.stdout.write(
            self.style.SUCCESS(
                f"Fertig: {s['rendered']} neu gerendert in {s['seconds']} s, {s['assigned']} Clips zugeordnet"
            )
        )
