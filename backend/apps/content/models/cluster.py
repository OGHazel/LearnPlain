from django.db import models


class ContentImport(models.Model):
    """Ein Importlauf. Die neueste ID ist die Inhaltsversion für den Cache."""

    created = models.DateTimeField(auto_now_add=True)
    stats = models.JSONField(default=dict)


class Cluster(models.Model):
    id = models.CharField(primary_key=True, max_length=16)
    order = models.PositiveSmallIntegerField()
    level = models.CharField(max_length=2)
    half = models.CharField(max_length=8, blank=True)
    title = models.CharField(max_length=120)
    blocks = models.JSONField(default=list)
    scenarios = models.JSONField(default=list)
    new_words = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["order"]

    def __str__(self):
        return f"{self.id} {self.title}"
