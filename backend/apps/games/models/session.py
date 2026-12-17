"""Gespielte Runden und einzelne Antworten."""
from django.conf import settings
from django.db import models



class GameSession(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="game_sessions")
    slot = models.ForeignKey("content.GameSlot", on_delete=models.SET_NULL, null=True)
    game = models.CharField(max_length=32)          # bleibt erhalten, auch wenn Slots neu importiert werden
    cluster = models.CharField(max_length=16)
    tier = models.PositiveSmallIntegerField()
    started = models.DateTimeField(auto_now_add=True)
    finished = models.DateTimeField(null=True)
    total = models.PositiveSmallIntegerField(default=0)
    correct = models.PositiveSmallIntegerField(default=0)
    duration_ms = models.PositiveIntegerField(default=0)
    items = models.JSONField(default=list)          # ausgelieferte IDs: nur diese nimmt finish an

    class Meta:
        indexes = [models.Index(fields=["user", "cluster", "game"])]


class Attempt(models.Model):
    session = models.ForeignKey(GameSession, on_delete=models.CASCADE, related_name="attempts")
    item_id = models.CharField(max_length=80)
    correct = models.BooleanField()
    answer = models.CharField(max_length=300, blank=True)
    ms = models.PositiveIntegerField(default=0)
