from collections.abc import Iterable
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import models

from family_bot.domain.schedule import event_reminder_dues


class ReminderManager(models.Manager):
    def book_for_event(self, event: models.Model, now: datetime, zone: ZoneInfo) -> None:
        """Makes the next time of each of the event's remind_before offsets its only pending reminders.

        Called when an event is saved and after each of its reminders, so a repeating plan books its next one.
        """
        offsets = [timedelta(minutes=minutes) for minutes in event.remind_before]
        dues = event_reminder_dues(event.starts_on, event.starts_at, event.recurrence, offsets, now, zone)
        Status = self.model.Status
        kind = self.model.Kind.EVENT_SOON
        # Only future ones: a reminder already due is the sender's to send or skip.
        self.filter(event=event, kind=kind, status=Status.PENDING, due_at__gt=now).exclude(due_at__in=dues).update(
            status=Status.CANCELLED
        )
        for due_at in dues:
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
        return self.filter(
            chat_id=chat_id, kind=self.model.Kind.CUSTOM, status=self.model.Status.PENDING
        ).prefetch_related("people")

    def sent_as(self, chat_id: int, message_ids: Iterable[int]) -> models.QuerySet:
        """The reminders the bot sent as these messages, to tie a reply to its plan."""
        return self.filter(chat_id=chat_id, sent_message_id__in=list(message_ids)).select_related("event")

    def due(self, chat_id: int, now: datetime) -> models.QuerySet:
        return self.filter(chat_id=chat_id, status=self.model.Status.PENDING, due_at__lte=now)

    def stuck_sending(self, chat_id: int, since_before: datetime) -> models.QuerySet:
        """Reminders left in `sending` by a crash: sending began no later than their due time plus the late limit."""
        return self.filter(chat_id=chat_id, status=self.model.Status.SENDING, due_at__lt=since_before)
