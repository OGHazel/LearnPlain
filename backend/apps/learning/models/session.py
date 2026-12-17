"""Tagessitzungen und jede einzelne Antwort."""
from django.conf import settings
from django.db import models


class LearnSession(models.Model):
    """Eine Sitzung mit fertig gebauten Aufgaben. tasks enthält auch die Lösungen und den
    Bearbeitungsstand je Aufgabe; an den Client gehen die Aufgaben ohne Lösungen."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="learn_sessions")
    day = models.DateField()
    kind = models.CharField(max_length=12)            # lesson, consolidate, review, check, entry, scenario, prep
    lesson_id = models.CharField(max_length=16, blank=True)
    scenario_id = models.CharField(max_length=24, blank=True)
    unit = models.PositiveSmallIntegerField(null=True, blank=True)   # Einheit des Szenarios
    tasks = models.JSONField(default=list)
    pos = models.PositiveIntegerField(default=0)
    stats = models.JSONField(default=dict)
    created = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "day"])]


class Answer(models.Model):
    session = models.ForeignKey(LearnSession, on_delete=models.CASCADE, related_name="answers")
    index = models.PositiveIntegerField()
    task_type = models.CharField(max_length=12)
    given = models.JSONField()
    ok = models.BooleanField(null=True)               # None: Aufgabe ohne richtig/falsch (z. B. Erklärung)
    at = models.DateTimeField(auto_now_add=True)


class ErrorLog(models.Model):
    """Ein Fehler mit Fehlercode (GEN, SE, …). Grundlage für Baustellen."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="error_logs")
    code = models.CharField(max_length=4)
    day = models.DateField()
    session = models.ForeignKey(LearnSession, on_delete=models.SET_NULL, null=True, blank=True)

    class Meta:
        indexes = [models.Index(fields=["user", "day"])]


class SpeedRun(models.Model):
    """Tempo-Runde (45 s): Aufgaben mit Lösungen bleiben hier, bewertet wird beim Abschluss."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="speed_runs")
    day = models.DateField()
    items = models.JSONField(default=list)
    correct = models.PositiveSmallIntegerField(default=0)
    total = models.PositiveSmallIntegerField(default=0)
    per_min = models.PositiveSmallIntegerField(default=0)
    created = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)
