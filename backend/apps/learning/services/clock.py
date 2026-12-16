"""Heute und jetzt an einer Stelle, damit Tests die Zeit steuern können.
Ein Lerntag ist der Kalendertag in settings.TIME_ZONE (Europe/Berlin)."""
from datetime import date, datetime, time, timedelta

from django.utils import timezone


def today() -> date:
    return timezone.localdate()


def local_date(dt: datetime) -> date:
    return timezone.localtime(dt).date()


def start_of(day: date) -> datetime:
    """Beginn eines Kalendertags als aware datetime."""
    return timezone.make_aware(datetime.combine(day, time.min))


def day_offset(days: int) -> datetime:
    """Beginn des Tages heute + days. Karten mit due < start_of(morgen) sind heute fällig."""
    return start_of(today() + timedelta(days=days))
