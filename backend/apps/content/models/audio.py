from django.db import models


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
