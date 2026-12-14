import logging
from collections.abc import Callable, Sequence
from datetime import datetime

from django.db import DatabaseError
from django.utils import timezone

from family_bot.ai.ports import AIError, StructuredRequest, Task
from family_bot.ai.prompts import with_voice
from family_bot.ai.router import ModelRouter
from family_bot.domain.announcements import Announcement
from family_bot.messaging.ports import DeliveryFailed, Messenger
from family_bot.models import AnnouncedCapability, ChatMessage
from family_bot.services.capabilities import Feature, all_capabilities
from family_bot.services.chat_lines import section

logger = logging.getLogger(__name__)

_PROMPT = "announce_v1"
_MAX_TOKENS = 2000
_MAX_LENGTH = 1000


class WhatsNew:
    """Use case: after a release, tells the family once what the bot can do now that it could not before.

    What is new comes from the features' `capabilities`, never from a list kept by hand, so a new feature is
    announced by being wired in. Abilities count as told only once the message is out (or the AI finds nothing
    really new), so a failure tries again at the next start.
    """

    def __init__(
        self,
        router: ModelRouter,
        messenger: Messenger,
        family_chat_id: int,
        features: Sequence[Feature],
        clock: Callable[[], datetime] = timezone.now,
    ) -> None:
        self._router = router
        self._messenger = messenger
        self._chat_id = family_chat_id
        self._features = features
        self._clock = clock

    def announce(self) -> str | None:
        """Sends the message about new abilities, if there are any. Returns what was sent."""
        current = all_capabilities(self._features)
        known = set(AnnouncedCapability.objects.values_list("text", flat=True))
        new = [capability for capability in current if capability not in known]
        if not new:
            return None
        request = StructuredRequest(
            system=with_voice(_PROMPT),
            user="\n\n".join(
                [
                    section("New: what you can do now that the family has not heard about", new),
                    section("What you could already do", [c for c in current if c in known]),
                ]
            ),
            schema=Announcement,
            max_tokens=_MAX_TOKENS,
        )
        try:
            text = (self._router.generate_structured(Task.ANNOUNCE, request).value.text or "").strip()
        except AIError as error:
            logger.warning("New abilities not announced, the AI call failed: %s", type(error).__name__)
            return None
        text = text[:_MAX_LENGTH]
        sent_id = self._send(text) if text else None
        if text and sent_id is None:
            return None
        # Marked told before anything else can fail: the family must never get the same news twice.
        AnnouncedCapability.objects.bulk_create([AnnouncedCapability(text=c) for c in new], ignore_conflicts=True)
        if sent_id is None:
            logger.info("Nothing really new to announce in %d reworded abilities", len(new))
            return None
        logger.info("Announced %d new abilities", len(new))
        try:
            ChatMessage.objects.record_bot_message(self._chat_id, sent_id, text, self._clock())
        except DatabaseError:
            logger.exception("Announcement sent but not kept in the chat history")
        return text

    def _send(self, text: str) -> int | None:
        try:
            return self._messenger.send(self._chat_id, text)
        except DeliveryFailed as error:
            logger.warning("New abilities not announced, the message was not delivered: %s", error)
            return None
