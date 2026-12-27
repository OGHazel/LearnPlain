"""Vereinfachtes SM-2. Noten: 0 = falsch, 1 = schwer, 2 = gut, 3 = leicht.

Bewusst klein gehalten; kann später durch FSRS ersetzt werden, ohne die Schnittstelle zu ändern.
"""

from datetime import timedelta

from django.utils import timezone

MASTERED_DAYS = 21


def schedule(state, grade: int, now=None, elapsed: int | None = None):
    """elapsed: Kalendertage seit der letzten Wiederholung. Kam die Karte früher dran als geplant (angetippt oder
    am selben Tag noch einmal), wächst der Abstand nur anteilig zur wirklich vergangenen Zeit: am selben Tag gar
    nicht, zur Hälfte der Zeit halb so viel wie sonst."""
    now = now or timezone.now()
    grade = max(0, min(3, grade))
    factor = {0: 0, 1: 1.2, 2: state.ease, 3: state.ease * 1.3}[grade]
    if grade == 0:
        state.lapses += 1
        state.reps = 0
        state.interval = 0
        state.ease = max(1.3, state.ease - 0.2)
        state.due = now + timedelta(minutes=10)
    elif elapsed is not None and state.reps and elapsed < int(state.interval):
        state.interval = round(state.interval + elapsed * (factor - 1), 1)
        state.due = now + timedelta(days=state.interval)
    else:
        state.reps += 1
        if state.reps == 1:
            state.interval = 1 if grade < 3 else 3
        elif state.reps == 2:
            state.interval = 3 if grade < 3 else 6
        else:
            state.interval = round(state.interval * factor, 1)
        state.ease = max(1.3, state.ease + {1: -0.15, 2: 0, 3: 0.15}[grade])
        state.due = now + timedelta(days=state.interval)
    state.last_grade = grade
    return state
