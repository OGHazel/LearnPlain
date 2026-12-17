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
