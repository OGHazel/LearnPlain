"""Fortschrittsseite: alles, was der Lernende über seinen Stand sehen soll, in einem Abruf."""

from apps.learning.services import insights, speed


def overview(user) -> dict:
    sites = insights.sites(user)
    return {
        "can": insights.can(user),
        "cheat": insights.cheat(user),
        "memory": insights.memory(user),
        "sites": sites["open"],
        "sites_done": sites["done"],
        "sound_sites": insights.sound_sites(user),
        "numbers": insights.numbers(user, speed.last_per_min(user)),
    }
