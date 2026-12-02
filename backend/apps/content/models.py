"""Lerninhalte. Quelle der Wahrheit sind die JSON-Dateien im content-Ordner;
diese Tabellen werden von `manage.py import_content` befüllt."""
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


class Text(models.Model):
    id = models.CharField(primary_key=True, max_length=80)
    cluster = models.ForeignKey(Cluster, on_delete=models.CASCADE, related_name="texts")
    scen = models.PositiveSmallIntegerField(null=True)
    kind = models.CharField(max_length=16)
    title = models.CharField(max_length=200, blank=True)
    data = models.JSONField(default=dict)


class Puzzle(models.Model):
    id = models.CharField(primary_key=True, max_length=40)
    cluster = models.ForeignKey(Cluster, on_delete=models.CASCADE, related_name="puzzles")
    scen = models.PositiveSmallIntegerField()
    es = models.TextField()
    de = models.TextField()
    traps = models.JSONField(default=list)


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


class AudioClip(models.Model):
    """Vorgerendertes Audio. Der Hash aus Text, Stimme und Engine ist zugleich der Dateiname."""
    item_kind = models.CharField(max_length=16)   # word, example, puzzle, text
    item_id = models.CharField(max_length=80)
    text = models.TextField()
    voice = models.CharField(max_length=80)
    hash = models.CharField(max_length=40, db_index=True)
    file = models.CharField(max_length=120)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["item_kind", "item_id"], name="audio_unique_item")]
