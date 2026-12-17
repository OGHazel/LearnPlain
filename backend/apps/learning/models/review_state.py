"""Wiederholungsplan pro Nutzer und Lerneinheit (Wort oder Satz)."""

from django.conf import settings
from django.db import models
from django.utils import timezone


class ReviewState(models.Model):
    """skill: recognize (Wort erkennen), produce (Wort selbst sagen/schreiben), rule (Regelkarte)."""

    RECOGNIZE, PRODUCE, RULE = "recognize", "produce", "rule"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="reviews")
    item_kind = models.CharField(max_length=16)  # word, puzzle, rule
    item_id = models.CharField(max_length=80)
    skill = models.CharField(max_length=10, default=RECOGNIZE)
    due = models.DateTimeField(default=timezone.now, db_index=True)
    interval = models.FloatField(default=0)  # Tage
    ease = models.FloatField(default=2.5)
    reps = models.PositiveIntegerField(default=0)
    lapses = models.PositiveIntegerField(default=0)
    last_grade = models.PositiveSmallIntegerField(null=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["user", "item_kind", "item_id", "skill"], name="review_unique_item_skill")
        ]
        indexes = [models.Index(fields=["user", "due"])]
