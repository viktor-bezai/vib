from django.db import models

from family_bot.models.media_item import MediaItem


class Joke(models.Model):
    """A joke the bot sent. The joke limits count these. Made from chat, so it is deleted with the chat after 7 days."""

    chat_id = models.BigIntegerField()
    text = models.TextField()
    reply_to_message_id = models.BigIntegerField()
    sent_message_id = models.BigIntegerField()
    sent_at = models.DateTimeField()
    # The old kept photo it came with, so the same one is not brought up twice in a week.
    media = models.ForeignKey(MediaItem, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")

    class Meta:
        db_table = "family_bot_jokes"
        ordering = ("-sent_at",)
        indexes = [models.Index(fields=("chat_id", "sent_at"), name="joke_recent_idx")]

    def __str__(self) -> str:
        return f"Joke at {self.sent_at:%Y-%m-%d %H:%M}"
