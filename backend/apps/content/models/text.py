from django.db import models

from .cluster import Cluster


class Text(models.Model):
    id = models.CharField(primary_key=True, max_length=80)
    cluster = models.ForeignKey(Cluster, on_delete=models.CASCADE, related_name="texts")
    scen = models.PositiveSmallIntegerField(null=True)
    kind = models.CharField(max_length=16)
    title = models.CharField(max_length=200, blank=True)
    data = models.JSONField(default=dict)
