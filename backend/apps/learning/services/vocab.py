"""Wörter im Vokabelheft: getrennt geplant für Erkennen und Selbst-Sagen."""
from . import clock, reviews


def add_words(user, ids) -> int:
    """Neue Wörter anlegen, versetzt fällig wie im Prototyp: Sagen ab morgen, Erkennen ab übermorgen
    (jedes zweite Wort einen Tag später). Gibt die Zahl der wirklich neuen Wörter zurück."""
    n = 0
    for k, wid in enumerate(ids):
        n += reviews.add_new(user, "word", wid, reviews.PRODUCE, clock.day_offset(1 + k % 2))
        reviews.add_new(user, "word", wid, reviews.RECOGNIZE, clock.day_offset(2 + k % 2))
    return n
