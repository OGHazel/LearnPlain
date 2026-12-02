from django.utils import timezone

from .models import ReviewState
from .srs import schedule


def record(user, item_kind: str, item_id: str, grade: int) -> ReviewState:
    st, _ = ReviewState.objects.get_or_create(user=user, item_kind=item_kind, item_id=item_id)
    schedule(st, grade)
    st.save()
    return st


def due_ids(user, item_kind: str, candidates=None, limit: int = 50) -> list[str]:
    qs = ReviewState.objects.filter(user=user, item_kind=item_kind, due__lte=timezone.now()).order_by("due")
    if candidates is not None:
        qs = qs.filter(item_id__in=list(candidates))
    return list(qs.values_list("item_id", flat=True)[:limit])


def seen_ids(user, item_kind: str) -> set[str]:
    return set(ReviewState.objects.filter(user=user, item_kind=item_kind).values_list("item_id", flat=True))
