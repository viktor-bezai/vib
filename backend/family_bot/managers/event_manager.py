from datetime import date

from django.db import models
from django.db.models import Q


class EventManager(models.Manager):
    def upcoming(self, chat_id: int, today: date) -> models.QuerySet:
        """Active events from today on, and every repeating one: what the AI needs to know about plans."""
        return (
            self.filter(chat_id=chat_id, status=self.model.Status.ACTIVE)
            .filter(Q(starts_on__gte=today) | ~Q(recurrence=""))
            .prefetch_related("people")
        )
