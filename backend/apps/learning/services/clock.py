"""Heute und jetzt an einer Stelle, damit Tests die Zeit steuern können.
Ein Lerntag ist der Kalendertag in settings.TIME_ZONE (Europe/Berlin)."""

from contextlib import contextmanager
from contextvars import ContextVar
from datetime import date, datetime, time, timedelta

from django.utils import timezone


_simulated: ContextVar[date | None] = ContextVar("simulated_day", default=None)


def _base_today() -> date:
    return timezone.localdate()


def today() -> date:
    """Heutiger Kalendertag (Europe/Berlin); im Zeitraffer der simulierte Tag."""
    return _simulated.get() or _base_today()


@contextmanager
def simulated(day: date):
    """Für den Zeitraffer: innerhalb des Blocks gilt day als heute (threadsicher über ContextVar)."""
    token = _simulated.set(day)
    try:
        yield
    finally:
        _simulated.reset(token)


def local_date(dt: datetime) -> date:
    return timezone.localtime(dt).date()


def start_of(day: date) -> datetime:
    """Beginn eines Kalendertags als aware datetime."""
    return timezone.make_aware(datetime.combine(day, time.min))


def day_offset(days: int) -> datetime:
    """Beginn des Tages heute + days. Karten mit due < start_of(morgen) sind heute fällig."""
    return start_of(today() + timedelta(days=days))
