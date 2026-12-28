"""Lernstapel aus Paketen der Art „deck“."""

from django.db import models


class Deck(models.Model):
    id = models.CharField(primary_key=True, max_length=40)  # id des Pakets
    title = models.CharField(max_length=200)
    version = models.CharField(max_length=20)
    license = models.CharField(max_length=80)
    authors = models.JSONField(default=list)
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["order"]


class Card(models.Model):
    """Eine Karte. data: q, a (Liste), wrong, why, source."""

    id = models.CharField(primary_key=True, max_length=80)  # „stapel:karte“, zugleich Schlüssel des Lernstands
    deck = models.ForeignKey(Deck, on_delete=models.CASCADE, related_name="cards")
    order = models.PositiveIntegerField(default=0)
    type = models.CharField(max_length=8)  # qa, cloze, choice
    data = models.JSONField(default=dict)

    class Meta:
        ordering = ["order"]
