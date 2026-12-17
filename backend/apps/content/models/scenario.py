from django.db import models

from .cluster import Cluster


class Scenario(models.Model):
    """Ein Alltags-Szenario mit Einheiten (Wörter, Sprachmittel, Rollenspiel, Generalprobe).
    Der Inhalt liegt als JSON in data, so wie in <Cluster>/scenarios.json."""
    id = models.CharField(primary_key=True, max_length=24)
    cluster = models.ForeignKey(Cluster, on_delete=models.CASCADE, related_name="scenario_set")
    order = models.PositiveSmallIntegerField()          # Reihenfolge über alle Cluster
    title = models.CharField(max_length=200)
    data = models.JSONField(default=dict)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.id} {self.title}"


class SpeechSet(models.Model):
    """Laute und Minimalpaare fürs Sprechen (speech.json). Eine Zeile, id = "default"."""
    id = models.CharField(primary_key=True, max_length=16)
    data = models.JSONField(default=dict)
