from django.db import models

from family_bot.domain.files import FileKind
from family_bot.managers.chat_message_manager import ChatMessageManager
from family_bot.models.family_member import FamilyMember


class ChatMessage(models.Model):
    """A raw message from the family chat. Kept 7 days, then deleted (docs/PLAN.md 1.4)."""

    MAX_ANALYSIS_ATTEMPTS = 3

    chat_id = models.BigIntegerField()
    message_id = models.BigIntegerField()
    author = models.ForeignKey(FamilyMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="messages")
    author_telegram_id = models.BigIntegerField(null=True, blank=True, help_text="Empty for the bot's own messages.")
    text = models.TextField(blank=True, help_text="Empty for a file with no caption.")
    forwarded_from = models.CharField(
        max_length=255, blank=True, help_text="Who wrote a forwarded message; the author only shared it."
    )
    # A picture's, PDF's or voice message's Telegram id and what the AI read or heard in it on arrival.
    # The file itself is never stored.
    file_id = models.CharField(max_length=255, blank=True)
    file_kind = models.CharField(max_length=16, blank=True, choices=[(kind.value, kind.label) for kind in FileKind])
    file_text = models.TextField(blank=True, help_text="Empty with a file id: the file could not be read.")
    sent_at = models.DateTimeField(help_text="The message's own time: 'tomorrow' is read from it.")
    edited_at = models.DateTimeField(null=True, blank=True)
    # The Telegram id of the message this one replies to, so a reply to a reminder can be tied to its plan.
    reply_to_message_id = models.BigIntegerField(null=True, blank=True)
    # The bot's own answers are kept too, so a follow-up question can see what the bot said.
    from_bot = models.BooleanField(default=False)
    # Set when the assistant's answer was sent, so the burst does not answer it a second time.
    answered_at = models.DateTimeField(null=True, blank=True)
    # A message waits for analysis until analyzed_at is set or it fails MAX_ANALYSIS_ATTEMPTS times.
    analyzed_at = models.DateTimeField(null=True, blank=True)
    analysis_attempts = models.PositiveSmallIntegerField(default=0)
    # When an action from it was refused. After each start the bot reads it again, so a fix needs no retyping.
    not_done_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = ChatMessageManager()

    class Meta:
        db_table = "family_bot_chat_messages"
        ordering = ("sent_at",)
        constraints = [
            models.UniqueConstraint(fields=("chat_id", "message_id"), name="chat_message_unique_in_chat"),
        ]
        indexes = [
            models.Index(fields=("chat_id", "analyzed_at"), name="chat_message_analysis_idx"),
            models.Index(fields=("sent_at",), name="chat_message_sent_at_idx"),
        ]

    def __str__(self) -> str:
        return f"{self.chat_id}/{self.message_id}"
