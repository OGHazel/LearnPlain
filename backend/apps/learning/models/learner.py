"""Lernstand pro Person: Profil, Lektionen, Lerntage."""
from django.conf import settings
from django.db import models


class LearnerProfile(models.Model):
    """Entsteht mit der Einstufung. Ohne Profil zeigt die App zuerst die Einstufung."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="learner")
    placed_on = models.DateField()
    consolidate = models.CharField(max_length=16, blank=True)   # Lektion, die morgen gefestigt wird
    check_after = models.DateField(null=True, blank=True)        # ab diesem Tag ist die Nachprüfung fällig
    check_passed = models.BooleanField(default=False)
    # Lektionen, die schon geprüft wurden (Einstufung oder Einstiegs-Check). None = Profil von vor dem
    # Schnelldurchlauf: dann gibt es keine Einstiegs-Checks, der bisherige Weg bleibt.
    tested = models.JSONField(null=True, blank=True, default=None)


class LessonState(models.Model):
    LEARNED, SKIPPED = "learned", "skipped"
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="lesson_states")
    lesson_id = models.CharField(max_length=16)
    status = models.CharField(max_length=8, choices=[(LEARNED, "gelernt"), (SKIPPED, "übersprungen")])
    day = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "lesson_id"], name="lesson_state_unique")]


class DayLog(models.Model):
    """Ein Kalendertag (Europe/Berlin), an dem gelernt wurde."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="learn_days")
    day = models.DateField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "day"], name="day_log_unique")]


class ScenarioState(models.Model):
    """Fortschritt in einem Szenario: nächste Einheit, Tag des ersten Abschlusses."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="scenario_states")
    scenario_id = models.CharField(max_length=24)
    unit = models.PositiveSmallIntegerField(default=0)
    done_on = models.DateField(null=True, blank=True)
    updated = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "scenario_id"], name="uniq_scenario_state")]


class SoundStat(models.Model):
    """Wie oft ein Laut (rr, j, Vokale …) geprüft wurde und wie oft er gelang: Grundlage der Laut-Baustellen."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="sound_stats")
    sound = models.CharField(max_length=8)
    n = models.PositiveIntegerField(default=0)
    ok = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "sound"], name="uniq_sound_stat")]
