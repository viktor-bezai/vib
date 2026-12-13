from datetime import time

from django.db import models

from family_bot.domain.brief import brief_send_at


class MemoryManager(models.Manager):
    """Only memories in use: an archived one is history, kept for export but never shown to the AI."""

    def get_queryset(self) -> models.QuerySet:
        return super().get_queryset().filter(archived_at__isnull=True)

    def brief_schedule(self) -> time | None:
        """When the morning brief comes, or None while it is off (it has no items). The one home of this rule."""
        Kind = self.model.Kind
        if not self.filter(kind=Kind.BRIEF_ITEM).exists():
            return None
        return brief_send_at(self.filter(kind=Kind.BRIEF_TIME).values_list("text", flat=True))
