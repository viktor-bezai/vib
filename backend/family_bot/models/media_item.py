from django.db import models

from family_bot.domain.media import MediaKind
from family_bot.managers.media_item_manager import MediaItemManager
from family_bot.models.family_member import FamilyMember


class MediaItem(models.Model):
    """A photo, video or PDF from the family chat, kept for good (docs/PLAN.md 1.6). Telegram's id sends it again for
    free; our copy in the private bucket keeps it if that id ever stops working (a new bot token breaks them all).
    Not tied to its ChatMessage, which is deleted after 7 days.
    """

    MAX_COPY_ATTEMPTS = 3
    # The most a bot may download from Telegram. A bigger video keeps only its Telegram id.
    MAX_DOWNLOAD_BYTES = 20_000_000

    chat_id = models.BigIntegerField()
    message_id = models.BigIntegerField()
    kind = models.CharField(max_length=16, choices=[(kind.value, kind.label) for kind in MediaKind])
    author = models.ForeignKey(FamilyMember, null=True, blank=True, on_delete=models.SET_NULL, related_name="media")
    sent_at = models.DateTimeField()
    caption = models.TextField(blank=True)
    # What the AI saw when it arrived (a video: its preview frame; a round video: what was said; a PDF: its text),
    # to find it later.
    description = models.TextField(blank=True, help_text="Empty when it could not be read.")
    # What the family told the bot about it later, in a reply ("это выпускной Лизы"), one note a line.
    notes = models.TextField(blank=True)
    telegram_file_id = models.CharField(max_length=255)
    # The same for every copy of the file, so a forwarded one is not kept twice.
    telegram_file_unique_id = models.CharField(max_length=64, blank=True)
    media_type = models.CharField(max_length=64)
    size_bytes = models.PositiveBigIntegerField(null=True, blank=True)
    storage_key = models.CharField(max_length=255, blank=True, help_text="Empty until it is copied to the bucket.")
    copy_attempts = models.PositiveSmallIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    objects = MediaItemManager()

    class Meta:
        db_table = "family_bot_media_items"
        ordering = ("sent_at",)
        constraints = [
            models.UniqueConstraint(fields=("chat_id", "message_id"), name="media_item_unique_in_chat"),
            models.UniqueConstraint(
                fields=("chat_id", "telegram_file_unique_id"),
                condition=~models.Q(telegram_file_unique_id=""),
                name="media_item_file_kept_once",
            ),
        ]
        indexes = [models.Index(fields=("sent_at",), name="media_item_sent_at_idx")]

    @property
    def can_be_copied(self) -> bool:
        return self.size_bytes is None or self.size_bytes <= self.MAX_DOWNLOAD_BYTES

    def __str__(self) -> str:
        return f"{self.get_kind_display()} {self.chat_id}/{self.message_id}"
