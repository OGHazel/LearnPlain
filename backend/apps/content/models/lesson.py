from django.db import models

from .cluster import Cluster


class Lesson(models.Model):
    """Eine Grammatik-Lektion (kind=lesson) oder eine Nachprüfung (kind=check).
    Der Inhalt (Theorie, Aufgaben, Wörter) liegt als JSON in data, so wie in lessons.json."""
    id = models.CharField(primary_key=True, max_length=16)
    cluster = models.ForeignKey(Cluster, on_delete=models.CASCADE, related_name="lessons")
    order = models.PositiveSmallIntegerField()          # Kursreihenfolge über alle Cluster
    kind = models.CharField(max_length=8, default="lesson")
    block = models.PositiveSmallIntegerField(null=True)  # Index in Cluster.blocks
    title = models.CharField(max_length=200)
    data = models.JSONField(default=dict)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.id} {self.title}"


class PlacementItem(models.Model):
    """Eine Einstufungsfrage. data: s, o, a, code, lesson."""
    order = models.PositiveSmallIntegerField(unique=True)
    data = models.JSONField()

    class Meta:
        ordering = ["order"]
