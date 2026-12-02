from django.db import models

from .cluster import Cluster


class Word(models.Model):
    id = models.CharField(primary_key=True, max_length=80)
    cluster = models.ForeignKey(Cluster, on_delete=models.CASCADE, related_name="words")
    order = models.PositiveIntegerField()
    es = models.CharField(max_length=200)
    de = models.JSONField(default=list)
    wt = models.CharField("Wortart", max_length=8)
    gender = models.CharField(max_length=1, blank=True)
    kind = models.CharField(max_length=8, default="core")
    scen = models.JSONField(default=list)
    ex_es = models.TextField(blank=True)
    ex_de = models.TextField(blank=True)
    ff = models.TextField("False Friend", blank=True)
    mn = models.TextField("Merkhilfe", blank=True)
    emoji = models.CharField(max_length=16, blank=True)
    extra = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["cluster__order", "order"]
        indexes = [models.Index(fields=["cluster", "wt"])]

    def __str__(self):
        return self.es
