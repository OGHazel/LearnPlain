from datetime import timedelta

from django.utils import timezone

from apps.content.models import Word
from apps.learning.models import ReviewState
from apps.learning.services.srs import schedule

from .conftest import post


def test_srs_schedule():
    class S:  # minimaler Zustand ohne Datenbank
        reps = lapses = 0
        interval = 0.0
        ease = 2.5
        due = None
        last_grade = None

    s, now = S(), timezone.now()
    schedule(s, 2, now)
    assert s.interval == 1
    schedule(s, 2, now)
    assert s.interval == 3
    schedule(s, 2, now)
    assert s.interval == 7.5
    schedule(s, 0, now)
    assert s.interval == 0 and s.lapses == 1 and s.due - now == timedelta(minutes=10)


def test_review_endpoint(client):
    w = Word.objects.first()
    assert post(client, "/api/learning/review", {"item_id": w.id, "grade": 3}).json()["interval"] == 3
    assert ReviewState.objects.get(item_id=w.id).reps == 1
