import logging
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import DatabaseError, transaction
from django.utils import timezone

from family_bot.ai.ports import AIError, BudgetExceeded, OutOfFunds, StructuredRequest, Task, WebSearch
from family_bot.ai.prompts import with_voice
from family_bot.ai.router import ModelRouter
from family_bot.domain.answers import AnswerReply
from family_bot.messaging.ports import DeliveryFailed, Messenger
from family_bot.models import ChatMessage
from family_bot.services.capabilities import Feature
from family_bot.services.chat_lines import message_line, section
from family_bot.services.family_state import FamilyState
from family_bot.services.memory_context import AllMemories, MemoryContext

logger = logging.getLogger(__name__)

_PROMPT = "answer_question_v1"
RECENT_MESSAGES = 20
_MAX_ANSWER_LENGTH = 1500
_MAX_REPLIED_LENGTH = 1000
_MAX_TOKENS = 4000
# One question rarely needs more; each search costs $0.01 plus the tokens of its results.
_MAX_SEARCHES = 3
# Fixed texts: these situations need no AI, and the AI may be what is missing.
NO_BUDGET_REPLY = "Не могу ответить: лимит на ответы в этом месяце закончился."
FAILED_REPLY = "Сейчас не получилось ответить. Попробуй ещё раз чуть позже."
# A fixed text goes out once per this gap, so an outage does not fill the chat with the same line.
NOTICE_GAP = timedelta(hours=6)


class Assistant:
    """Use case: answers a message addressed to the bot right away, from memories, plans and recent chat,
    and from a web search when the question needs fresh facts from outside (weather, news, opening hours).

    Messages that are not questions (a plan, a fact, a rule) get no answer here: the analyzer saves them with
    the burst and shows a ✍. A sent answer marks the question answered and is kept in the chat history.
    """

    def __init__(
        self,
        router: ModelRouter,
        messenger: Messenger,
        family_chat_id: int,
        zone: ZoneInfo,
        features: Sequence[Feature] = (),
        memory_context: MemoryContext | None = None,
        clock: Callable[[], datetime] = timezone.now,
    ) -> None:
        """`features` are the other parts wired into the bot: what they can do is all the answer may promise."""
        self._router = router
        self._messenger = messenger
        self._chat_id = family_chat_id
        self._zone = zone
        self._memory_context = memory_context or AllMemories()
        self._clock = clock
        self._capabilities = tuple(dict.fromkeys([*self.capabilities, *(c for f in features for c in f.capabilities)]))
        # In memory on purpose: after a restart one more notice is fine.
        self._last_notice: dict[str, datetime] = {}

    @property
    def capabilities(self) -> tuple[str, ...]:
        return (
            "answer questions from what you remember and the recent chat",
            "search the internet for fresh facts: weather, news, opening hours, prices, recipes",
            "tag family members in your answer",
        )

    def answer(self, message: ChatMessage, replying_to: str | None = None) -> None:
        """Replies to the message in the chat when it is a question.

        `replying_to` is the text of the message it replies to, so "а почему?" can be understood.
        """
        now = self._clock()
        request = StructuredRequest(
            system=with_voice(_PROMPT),
            user=self._render(message, replying_to, now),
            schema=AnswerReply,
            max_tokens=_MAX_TOKENS,
            web_search=WebSearch(max_searches=_MAX_SEARCHES, timezone=self._zone.key),
        )
        try:
            reply = self._router.generate_structured(Task.ANSWER_QUESTION, request).value.reply
        except (BudgetExceeded, OutOfFunds) as error:
            logger.warning("No answer, no AI budget: %s", error)
            self._send(message, self._notice(NO_BUDGET_REPLY, now))
            return
        except AIError as error:
            logger.warning("No answer, the AI call failed: %s", type(error).__name__)
            self._send(message, self._notice(FAILED_REPLY, now))
            return

        text = (reply or "").strip()[:_MAX_ANSWER_LENGTH]
        sent_id = self._send(message, text)
        if sent_id is None:
            return
        logger.info("Answered message %s", message.message_id)
        try:
            with transaction.atomic():
                ChatMessage.objects.filter(pk=message.pk).update(answered_at=now)
                ChatMessage.objects.record_bot_message(self._chat_id, sent_id, text, now)
        except DatabaseError:
            # The answer is out; the cost is a possible second reply from the burst, so say it loudly.
            logger.exception("Answer to message %s sent but not saved", message.message_id)

    def _send(self, message: ChatMessage, text: str | None) -> int | None:
        if not text:
            return None
        try:
            return self._messenger.send(self._chat_id, text, reply_to=message.message_id)
        except DeliveryFailed as error:
            logger.warning("Could not send the answer: %s", error)
            return None

    def _notice(self, text: str, now: datetime) -> str | None:
        last = self._last_notice.get(text)
        if last is not None and now - last < NOTICE_GAP:
            return None
        self._last_notice[text] = now
        return text

    def _saved_reply_target(self, message: ChatMessage) -> ChatMessage | None:
        if message.reply_to_message_id is None:
            return None
        return (
            ChatMessage.objects.filter(chat_id=self._chat_id, message_id=message.reply_to_message_id)
            .select_related("author")
            .first()
        )

    def _render(self, message: ChatMessage, replying_to: str | None, now: datetime) -> str:
        zone = self._zone
        earlier = (
            ChatMessage.objects.filter(chat_id=self._chat_id, sent_at__lte=message.sent_at)
            .exclude(pk=message.pk)
            .select_related("author")
            .order_by("-sent_at", "-message_id")[:RECENT_MESSAGES]
        )
        asked = [message_line(message, zone, with_id=True)]
        replied = self._saved_reply_target(message)
        if replied is not None:
            # The saved row has what was read in a picture; Telegram gives only the caption.
            asked.append(f"It replies to this message: {message_line(replied, zone)}")
        elif replying_to:
            asked.append(f"It replies to this message: {replying_to[:_MAX_REPLIED_LENGTH]}")
        return "\n\n".join(
            [
                section("What you can do", list(self._capabilities)),
                *FamilyState.load(self._chat_id, now, zone, self._memory_context).sections(),
                section("Recent chat", [message_line(m, zone) for m in reversed(earlier)]),
                section("The message to answer", asked),
            ]
        )
