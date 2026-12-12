from datetime import datetime

from django.db import models


class ReminderManager(models.Manager):
    def book_event_soon(self, event: models.Model, due_at: datetime | None) -> None:
        """Makes due_at the event's only pending 1-hour reminder (none when due_at is None)."""
        Status = self.model.Status
        kind = self.model.Kind.EVENT_SOON
        self.filter(event=event, kind=kind, status=Status.PENDING).exclude(due_at=due_at).update(
            status=Status.CANCELLED
        )
        if due_at is None:
            return
        # A time can come back after a change (6 -> 7 -> 6), and the table allows one row per event and time.
        reminder, created = self.get_or_create(
            event=event, kind=kind, due_at=due_at, defaults={"chat_id": event.chat_id}
        )
        if not created and reminder.status == Status.CANCELLED:
            reminder.status = Status.PENDING
            reminder.save(update_fields=("status",))

    def cancel_pending_for(self, event: models.Model) -> None:
        self.filter(event=event, status=self.model.Status.PENDING).update(status=self.model.Status.CANCELLED)

    def pending_custom(self, chat_id: int) -> models.QuerySet:
        """Reminders someone asked for that are still to be sent."""
        return self.filter(chat_id=chat_id, kind=self.model.Kind.CUSTOM, status=self.model.Status.PENDING)
