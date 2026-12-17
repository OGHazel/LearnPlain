"""Story-Modul (Platzhalter). Kapitel und Dialogbäume werden später gemeinsam geplant
und dann hier bzw. im content-Ordner gepflegt."""

from django.db import models

from apps.content.models import Cluster


class Chapter(models.Model):
    cluster = models.ForeignKey(Cluster, on_delete=models.CASCADE, related_name="chapters")
    order = models.PositiveSmallIntegerField()
    title = models.CharField(max_length=200)
    data = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["cluster__order", "order"]
