from django.db import models


class Joke(models.Model):
    """A joke the bot sent. The joke limits count these. Made from chat, so it is deleted with the chat after 7 days."""

    chat_id = models.BigIntegerField()
    text = models.TextField()
    reply_to_message_id = models.BigIntegerField()
    sent_message_id = models.BigIntegerField()
    sent_at = models.DateTimeField()

    class Meta:
        db_table = "family_bot_jokes"
        ordering = ("-sent_at",)
        indexes = [models.Index(fields=("chat_id", "sent_at"), name="joke_recent_idx")]

    def __str__(self) -> str:
        return f"Joke at {self.sent_at:%Y-%m-%d %H:%M}"
