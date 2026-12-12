from datetime import datetime, timedelta

from family_bot.models import ChatMessage, Joke

RAW_MESSAGE_RETENTION = timedelta(days=7)


def is_expired(sent_at: datetime, now: datetime) -> bool:
    """Whether raw chat this old is past keeping. The cleanup and the collector share this rule."""
    return sent_at < now - RAW_MESSAGE_RETENTION


def delete_expired_messages(now: datetime) -> int:
    """Deletes raw chat, and the jokes made from it, older than 7 days (docs/PLAN.md 1.4). Returns the messages
    deleted. Saved memories and events stay."""
    Joke.objects.filter(sent_at__lt=now - RAW_MESSAGE_RETENTION).delete()
    _, per_model = ChatMessage.objects.filter(sent_at__lt=now - RAW_MESSAGE_RETENTION).delete()
    return per_model.get(ChatMessage._meta.label, 0)
