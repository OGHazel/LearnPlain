from django.contrib import admin

from .models import Attempt, GameSession


class AttemptInline(admin.TabularInline):
    model = Attempt
    extra = 0


@admin.register(GameSession)
class GameSessionAdmin(admin.ModelAdmin):
    list_display = ("user", "cluster", "game", "tier", "correct", "total", "started")
    list_filter = ("game", "cluster", "user")
    inlines = [AttemptInline]
