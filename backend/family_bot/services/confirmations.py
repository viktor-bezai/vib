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

    When the bot already answered the same message, the AI sees that answer and may stay silent, but only when
    the answer itself holds every time and key word of the facts: a plan never goes unconfirmed.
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

    def write(self, reply: Reply, answering: ChatMessage | None) -> str | None:
        """The confirmation to send, or None when the bot's answer to the same message already said it all."""
        said = ChatMessage.objects.bot_answer_to(self._chat_id, answering.message_id) if answering else None
        line = self._ask(reply, answering, said)
        if line is not None and line.text is None:
            if said is not None and keeps_facts(reply.facts, reply.keep, said.text):
                logger.info("No confirmation for message %s: the answer already said it", said.reply_to_message_id)
                return None
            logger.warning("Confirmation goes out plain: the AI stayed silent, but no answer said every fact")
            line = None
        text = (self._checked(line.text, reply) if line else None) or reply.facts
        return f"{text}\n{reply.exact}" if reply.exact else text

    def _ask(self, reply: Reply, answering: ChatMessage | None, said: ChatMessage | None) -> ConfirmationText | None:
        request = StructuredRequest(
            system=with_voice(_PROMPT),
            user=self._render(reply, answering, said, self._clock()),
            schema=ConfirmationText,
            max_tokens=_MAX_TOKENS,
        )
        try:
            return self._router.generate_structured(Task.CONFIRM, request).value
        except AIError as error:
            logger.warning("Confirmation goes out plain, the AI call failed: %s", type(error).__name__)
            return None

    def _checked(self, text: str, reply: Reply) -> str | None:
        text = text.strip()
        if not text or len(text) > _MAX_LENGTH or not keeps_facts(reply.facts, reply.keep, text):
            logger.warning("Confirmation goes out plain: the AI line was empty, too long or lost a day or time")
            return None
        return text

    def _render(self, reply: Reply, answering: ChatMessage | None, said: ChatMessage | None, now: datetime) -> str:
        asked = [message_line(answering, self._zone)] if answering else []
        answered = [message_line(said, self._zone)] if said else []
        facts = [reply.facts] + (["A list goes under your line, as is."] if reply.exact else [])
        return "\n\n".join(
            [
                *FamilyState.load(self._chat_id, now, self._zone, self._memory_context).sections(),
                section("The message you answer", asked),
                section("Your answer to it, already sent", answered),
                section("The facts to say", facts),
            ]
        )
