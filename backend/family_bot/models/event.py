from django.db import models

from family_bot.managers.event_manager import EventManager
from family_bot.models.chat_message import ChatMessage
from family_bot.models.family_member import FamilyMember
from family_bot.models.memory import Memory


class Event(models.Model):
    """A plan the family talked about: a rehearsal, a doctor's visit, a birthday."""

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        CANCELLED = "cancelled", "Cancelled"

    chat_id = models.BigIntegerField()
    title = models.CharField(max_length=200)
    # Local date and time in the family's time zone, so "every Monday at 17:00" stays 17:00 across DST.
    starts_on = models.DateField()
    starts_at = models.TimeField(null=True, blank=True, help_text="Empty when only the day is known.")
    recurrence = models.CharField(max_length=200, blank=True, help_text="An RRULE, empty for a one-time event.")
    people = models.ManyToManyField(FamilyMember, blank=True, related_name="events")
    # Chosen by the AI from the family's rules; kept so each repeat books the same reminders again.
    remind_before = models.JSONField(
        default=list, blank=True, help_text="Minutes before the start (00:00 when there is no time) to remind."
    )
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.ACTIVE)
    created_by = models.ForeignKey(
        FamilyMember, null=True, blank=True, on_delete=models.PROTECT, related_name="events_created"
    )
    source_message = models.ForeignKey(
        ChatMessage, null=True, blank=True, on_delete=models.SET_NULL, related_name="events"
    )
    # The yearly event of a birthday or anniversary. Archiving the memory cancels it; deleting the memory for good
    # (the admin's "Erase") deletes it too.
    memory = models.ForeignKey(Memory, null=True, blank=True, on_delete=models.CASCADE, related_name="events")
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = EventManager()

    class Meta:
        db_table = "family_bot_events"
        ordering = ("starts_on", "starts_at")
        indexes = [models.Index(fields=("chat_id", "status", "starts_on"), name="event_upcoming_idx")]

    def __str__(self) -> str:
        return f"{self.starts_on} {self.title}"
