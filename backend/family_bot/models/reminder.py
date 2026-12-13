from django.db import models

from family_bot.managers.reminder_manager import ReminderManager
from family_bot.models.event import Event
from family_bot.models.family_member import FamilyMember


class Reminder(models.Model):
    """One message the bot must send at due_at, exactly once."""

    class Kind(models.TextChoices):
        BRIEF = "brief", "Morning brief"  # Its time and items are the family's memories.
        EVENT_SOON = "event_soon", "Before an event"  # At one of the event's remind_before offsets.
        CUSTOM = "custom", "Custom"  # "@bot remind us at 15:00 to ..."

    class Status(models.TextChoices):
        # PENDING -> SENDING is saved before the Telegram call, so a crash can never send twice.
        PENDING = "pending", "Pending"
        SENDING = "sending", "Sending"
        SENT = "sent", "Sent"
        FAILED = "failed", "Failed"
        CANCELLED = "cancelled", "Cancelled"
        # Not sent on purpose: its time passed while the bot was down, and a stale reminder only confuses.
        SKIPPED = "skipped", "Skipped (too late)"

    kind = models.CharField(max_length=16, choices=Kind.choices)
    chat_id = models.BigIntegerField()
    event = models.ForeignKey(Event, null=True, blank=True, on_delete=models.CASCADE, related_name="reminders")
    text = models.TextField(blank=True, help_text="Only for custom reminders.")
    # Who a custom reminder is for; an event reminder tags the event's people.
    people = models.ManyToManyField(FamilyMember, blank=True, related_name="reminders")
    due_at = models.DateTimeField()
    status = models.CharField(max_length=16, choices=Status.choices, default=Status.PENDING)
    attempts = models.PositiveSmallIntegerField(default=0)
    sent_at = models.DateTimeField(null=True, blank=True)
    # The bot's own message, so a reply "не нужно" to it can find this reminder.
    sent_message_id = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ReminderManager()

    class Meta:
        db_table = "family_bot_reminders"
        ordering = ("due_at",)
        indexes = [models.Index(fields=("status", "due_at"), name="reminder_due_idx")]
        constraints = [
            models.CheckConstraint(
                condition=~models.Q(kind="event_soon") | models.Q(event__isnull=False),
                name="reminder_event_soon_has_event",
            ),
            models.CheckConstraint(
                condition=~models.Q(kind="custom") | ~models.Q(text=""),
                name="reminder_custom_has_text",
            ),
            models.UniqueConstraint(
                fields=("chat_id", "due_at"),
                condition=models.Q(kind="brief"),
                name="reminder_one_brief_per_time",
            ),
            models.UniqueConstraint(
                fields=("event", "due_at"),
                condition=models.Q(kind="event_soon"),
                name="reminder_one_event_soon_per_time",
            ),
        ]

    def __str__(self) -> str:
        return f"{self.get_kind_display()} at {self.due_at:%Y-%m-%d %H:%M}"
