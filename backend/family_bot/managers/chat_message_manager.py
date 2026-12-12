from datetime import datetime

from django.db import models
from django.db.models import Max
from django.db.models.functions import Coalesce, Greatest


class ChatMessageManager(models.Manager):
    def awaiting_analysis(self, chat_id: int) -> models.QuerySet:
        """Messages not read by the analyzer yet, oldest first. A burst that failed too often is left out."""
        return self.filter(
            chat_id=chat_id, analyzed_at__isnull=True, analysis_attempts__lt=self.model.MAX_ANALYSIS_ATTEMPTS
        ).order_by("sent_at", "message_id")

    def last_activity(self, chat_id: int) -> datetime | None:
        """When the chat last had a new message or an edit."""
        latest = Greatest("sent_at", Coalesce("edited_at", "sent_at"))
        return self.filter(chat_id=chat_id).aggregate(latest=Max(latest))["latest"]
