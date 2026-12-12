import logging
from collections.abc import Callable
from datetime import datetime
from zoneinfo import ZoneInfo

from django.utils import timezone

from family_bot.ai.ports import AIError, BudgetExceeded, OutOfFunds, StructuredRequest, Task
from family_bot.ai.prompts import load_prompt
from family_bot.ai.router import ModelRouter
from family_bot.domain.answers import AnswerReply
from family_bot.messaging.ports import DeliveryFailed, Messenger
from family_bot.models import ChatMessage, Event, FamilyMember, Reminder
from family_bot.services.chat_lines import (
    event_line,
    local_time,
    member_line,
    memory_line,
    message_line,
    reminder_line,
    section,
)
from family_bot.services.memory_context import AllMemories, MemoryContext

logger = logging.getLogger(__name__)

_PROMPT = "answer_question_v1"
RECENT_MESSAGES = 20
_MAX_ANSWER_LENGTH = 1500
_MAX_TOKENS = 4000
# Fixed texts: these situations need no AI, and the AI may be what is missing.
NO_BUDGET_REPLY = "Не могу ответить: лимит на ответы в этом месяце закончился."
FAILED_REPLY = "Сейчас не получилось ответить. Попробуй ещё раз чуть позже."


class Assistant:
    """Use case: answers a message addressed to the bot right away, from memories, plans and recent chat.

    Messages that are not questions (a plan, a fact, a rule) get no answer here: the analyzer saves them with
    the burst and shows a ✍.
    """

    def __init__(
        self,
        router: ModelRouter,
        messenger: Messenger,
        family_chat_id: int,
        zone: ZoneInfo,
        memory_context: MemoryContext | None = None,
        clock: Callable[[], datetime] = timezone.now,
    ) -> None:
        self._router = router
        self._messenger = messenger
        self._chat_id = family_chat_id
        self._zone = zone
        self._memory_context = memory_context or AllMemories()
        self._clock = clock

    def answer(self, message: ChatMessage) -> str | None:
        """Replies to the message in the chat when it is a question. Returns what was sent."""
        request = StructuredRequest(
            system=load_prompt(_PROMPT),
            user=self._render(message, self._clock()),
            schema=AnswerReply,
            max_tokens=_MAX_TOKENS,
        )
        try:
            reply = self._router.generate_structured(Task.ANSWER_QUESTION, request).value.reply
        except (BudgetExceeded, OutOfFunds) as error:
            logger.warning("No answer, no AI budget: %s", error)
            reply = NO_BUDGET_REPLY
        except AIError as error:
            logger.warning("No answer, the AI call failed: %s", type(error).__name__)
            reply = FAILED_REPLY

        text = (reply or "").strip()[:_MAX_ANSWER_LENGTH]
        if not text:
            return None
        try:
            self._messenger.send(self._chat_id, text, reply_to=message.message_id)
        except DeliveryFailed as error:
            logger.warning("Could not send the answer: %s", error)
            return None
        logger.info("Answered message %s", message.message_id)
        return text

    def _render(self, message: ChatMessage, now: datetime) -> str:
        zone = self._zone
        today = now.astimezone(zone).date()
        earlier = (
            ChatMessage.objects.filter(chat_id=self._chat_id, sent_at__lte=message.sent_at)
            .exclude(pk=message.pk)
            .select_related("author")
            .order_by("-sent_at", "-message_id")[:RECENT_MESSAGES]
        )
        return "\n\n".join(
            [
                f"Now: {local_time(now, zone)} ({zone.key})",
                section("Family", [member_line(member) for member in FamilyMember.objects.filter(is_active=True)]),
                section("Memories", [memory_line(memory) for memory in self._memory_context.memories()]),
                section("Upcoming events", [event_line(e) for e in Event.objects.upcoming(self._chat_id, today)]),
                section(
                    "Pending reminders",
                    [reminder_line(r, zone) for r in Reminder.objects.pending_custom(self._chat_id)],
                ),
                section("Recent chat", [message_line(m, zone) for m in reversed(earlier)]),
                section("The message to answer", [message_line(message, zone, with_id=True)]),
            ]
        )
