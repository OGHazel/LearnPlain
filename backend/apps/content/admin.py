from django.contrib import admin

from .models import AudioClip, Cluster, GameSlot, GameType, Puzzle, Text, Word


@admin.register(Cluster)
class ClusterAdmin(admin.ModelAdmin):
    list_display = ("id", "level", "title", "new_words")


@admin.register(Word)
class WordAdmin(admin.ModelAdmin):
    list_display = ("es", "de", "wt", "cluster", "kind")
    list_filter = ("cluster", "wt", "kind")
    search_fields = ("es", "id")


@admin.register(Puzzle)
class PuzzleAdmin(admin.ModelAdmin):
    list_display = ("id", "es", "cluster")
    list_filter = ("cluster",)


@admin.register(GameSlot)
class GameSlotAdmin(admin.ModelAdmin):
    list_display = ("cluster", "order", "game", "focus", "tiers")
    list_filter = ("cluster", "game")


admin.site.register([Text, GameType, AudioClip])
admin.site.site_header = "Lernapp Spanisch"
