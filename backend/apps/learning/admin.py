from django.contrib import admin

from .models import ReviewState


@admin.register(ReviewState)
class ReviewStateAdmin(admin.ModelAdmin):
    list_display = ("user", "item_kind", "item_id", "due", "interval", "reps", "lapses")
    list_filter = ("item_kind", "user")
