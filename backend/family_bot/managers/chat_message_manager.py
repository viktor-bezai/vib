from collections.abc import Iterable
from datetime import datetime
from typing import TYPE_CHECKING

from django.db import models
from django.db.models import Max
from django.db.models.functions import Coalesce, Greatest

if TYPE_CHECKING:
    from family_bot.models import ChatMessage


class ChatMessageManager(models.Manager):
    def awaiting_analysis(self, chat_id: int) -> models.QuerySet:
        """Messages not read by the analyzer yet, oldest first. A burst that failed too often is left out."""
        return self.filter(
            chat_id=chat_id, analyzed_at__isnull=True, analysis_attempts__lt=self.model.MAX_ANALYSIS_ATTEMPTS
        ).order_by("sent_at", "message_id")

    def queue_not_done(self, chat_id: int, since: datetime) -> int:
        """Puts messages with a refused action, sent after `since`, back in line for the analyzer. Returns how many."""
        return self.filter(chat_id=chat_id, not_done_at__isnull=False, sent_at__gte=since).update(
            analyzed_at=None, analysis_attempts=0
        )

    def record_bot_message(
        self, chat_id: int, message_id: int, text: str, sent_at: datetime, reply_to: int | None = None
    ) -> models.Model:
        """Keeps what the bot said, already read: the analyzer must never act on the bot's own words."""
        return self.create(
            chat_id=chat_id,
            message_id=message_id,
            text=text,
            sent_at=sent_at,
            analyzed_at=sent_at,
            from_bot=True,
            reply_to_message_id=reply_to,
        )

    def bot_answer_to(self, chat_id: int, message_id: int) -> models.Model | None:
        """What the bot already said in reply to the message, so a later reply does not repeat it."""
        return self.filter(chat_id=chat_id, from_bot=True, reply_to_message_id=message_id).order_by("-sent_at").first()

    def last_activity(self, chat_id: int) -> datetime | None:
        """When the family last wrote or edited a message. The bot's own answers do not count: talking to the bot
        must not keep it from saving what was said."""
        latest = Greatest("sent_at", Coalesce("edited_at", "sent_at"))
        return self.filter(chat_id=chat_id, from_bot=False).aggregate(latest=Max(latest))["latest"]

    def by_message_id(self, chat_id: int, message_ids: Iterable[int]) -> dict[int, "ChatMessage"]:
        """The given messages of one chat with their authors, keyed by their Telegram id."""
        found = self.filter(chat_id=chat_id, message_id__in=set(message_ids)).select_related("author")
        return {message.message_id: message for message in found}
