"""Model-Schicht des Inhaltsmoduls: nur Tabellen, keine Logik.

Quelle der Wahrheit sind die JSON-Dateien im content-Ordner; diese Tabellen
befüllt `services.importer` (aufgerufen von `manage.py import_content`).
"""

from .audio import AudioClip
from .cluster import Cluster, ContentImport
from .deck import Card, Deck
from .game import GameSlot, GameType
from .lesson import Lesson, PlacementItem
from .puzzle import Puzzle
from .scenario import Scenario, SpeechSet
from .text import Text
from .word import Word

__all__ = [
    "AudioClip",
    "Card",
    "Cluster",
    "ContentImport",
    "Deck",
    "GameSlot",
    "GameType",
    "Lesson",
    "PlacementItem",
    "Puzzle",
    "Scenario",
    "SpeechSet",
    "Text",
    "Word",
]
