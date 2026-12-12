from datetime import datetime, timedelta

from family_bot.models import ChatMessage

RAW_MESSAGE_RETENTION = timedelta(days=7)


def delete_expired_messages(now: datetime) -> int:
    """Deletes raw chat older than 7 days (docs/PLAN.md 1.4). Saved memories and events stay."""
    _, per_model = ChatMessage.objects.filter(sent_at__lt=now - RAW_MESSAGE_RETENTION).delete()
    return per_model.get(ChatMessage._meta.label, 0)
