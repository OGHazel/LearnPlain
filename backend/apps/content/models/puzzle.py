from django.db import models

from .cluster import Cluster


class Puzzle(models.Model):
    id = models.CharField(primary_key=True, max_length=40)
    cluster = models.ForeignKey(Cluster, on_delete=models.CASCADE, related_name="puzzles")
    scen = models.PositiveSmallIntegerField()
    es = models.TextField()
    de = models.TextField()
    traps = models.JSONField(default=list)
