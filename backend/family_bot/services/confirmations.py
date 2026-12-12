import logging
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

from django.utils import timezone

from family_bot.actions import Reply
from family_bot.ai.ports import AIError, StructuredRequest, Task
from family_bot.ai.prompts import with_voice
from family_bot.ai.router import ModelRouter
from family_bot.domain.confirmations import ConfirmationText, keeps_facts
from family_bot.models import ChatMessage
from family_bot.services.chat_lines import message_line, section
from family_bot.services.family_state import FamilyState
from family_bot.services.memory_context import AllMemories, MemoryContext

logger = logging.getLogger(__name__)

_PROMPT = "confirm_v1"
_MAX_TOKENS = 2000
_MAX_LENGTH = 500


class ConfirmationWriter:
    """Says what an action saved in the bot's voice. The facts come from code, so the AI only adds the tone;
    when the AI fails or changes a time, the plain facts go out instead.
    """

    def __init__(
        self,
        router: ModelRouter,
        family_chat_id: int,
        zone: ZoneInfo,
        memory_context: MemoryContext | None = None,
        clock: Callable[[], datetime] = timezone.now,
    ) -> None:
        self._router = router
        self._chat_id = family_chat_id
        self._zone = zone
        self._memory_context = memory_context or AllMemories()
        self._clock = clock

    def write(self, reply: Reply, answering: ChatMessage | None) -> str:
        text = self._voiced(reply, answering) or reply.facts
        return f"{text}\n{reply.exact}" if reply.exact else text

    def _voiced(self, reply: Reply, answering: ChatMessage | None) -> str | None:
        now = self._clock()
        request = StructuredRequest(
            system=with_voice(_PROMPT),
            user=self._render(reply, answering, now),
            schema=ConfirmationText,
            max_tokens=_MAX_TOKENS,
        )
        try:
            text = self._router.generate_structured(Task.CONFIRM, request).value.text.strip()
        except AIError as error:
            logger.warning("Confirmation goes out plain, the AI call failed: %s", type(error).__name__)
            return None
        if not text or len(text) > _MAX_LENGTH or not keeps_facts(reply.facts, reply.keep, text):
            logger.warning("Confirmation goes out plain: the AI line was empty, too long or lost a day or time")
            return None
        return text

    def _render(self, reply: Reply, answering: ChatMessage | None, now: datetime) -> str:
        asked = [message_line(answering, self._zone)] if answering else []
        facts = [reply.facts] + (["A list goes under your line, as is."] if reply.exact else [])
        return "\n\n".join(
            [
                *FamilyState.load(self._chat_id, now, self._zone, self._memory_context).sections(),
                section("The message you answer", asked),
                section("The facts to say", facts),
            ]
        )
