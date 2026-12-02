from django.db import models

from .cluster import Cluster


class GameType(models.Model):
    id = models.CharField(primary_key=True, max_length=32)
    name = models.CharField(max_length=80)
    skill = models.CharField(max_length=80)
    input = models.CharField(max_length=32)
    auto = models.BooleanField(default=True)
    levels = models.JSONField(default=list)
    params = models.JSONField(default=dict)
    source = models.TextField(blank=True)

    def __str__(self):
        return self.name


class GameSlot(models.Model):
    """Ein Spiel in einem Cluster, mit Fokus, Stufen und vorberechnetem Inhaltspool."""
    cluster = models.ForeignKey(Cluster, on_delete=models.CASCADE, related_name="slots")
    order = models.PositiveSmallIntegerField()
    game = models.ForeignKey(GameType, on_delete=models.PROTECT)
    focus = models.CharField(max_length=120)
    tiers = models.JSONField(default=list)
    params = models.JSONField(default=dict)
    pool = models.JSONField(default=dict)    # {"1": [ids], "2": [...], "3": [...]}
    extra = models.JSONField(default=dict)   # traps, scen, tenses, trap_sentences

    class Meta:
        ordering = ["cluster__order", "order"]
        constraints = [models.UniqueConstraint(fields=["cluster", "order"], name="slot_unique_order")]

    def __str__(self):
        return f"{self.cluster_id} · {self.game_id} · {self.focus}"
