import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import DatabaseError, transaction
from django.utils import timezone

from family_bot.ai.ports import AIError, BudgetExceeded, OutOfFunds, StructuredRequest, Task, WebSearch
from family_bot.ai.prompts import with_voice
from family_bot.ai.router import ModelRouter
from family_bot.domain.answers import MAX_MEDIA_SENT, AnswerReply, MediaDelivery, MediaSearch
from family_bot.messaging.ports import DeliveryFailed, Messenger
from family_bot.models import ChatMessage, MediaItem
from family_bot.services.album import Album, SearchResult
from family_bot.services.capabilities import Feature, all_capabilities
from family_bot.services.chat_lines import message_line, section
from family_bot.services.family_state import FamilyState
from family_bot.services.memory_context import AllMemories, MemoryContext
from family_bot.storage.ports import StoreFailed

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
# When the model set erase_media for someone who may not: its reply may say "deleted", and it is not.
ERASE_NOT_ALLOWED_REPLY = "Это фото остаётся в семейном архиве."
ERASE_FAILED_REPLY = "Не получилось удалить из хранилища, фото пока на месте. Попробуй чуть позже."
# A fixed text goes out once per this gap, so an outage does not fill the chat with the same line.
NOTICE_GAP = timedelta(hours=6)


@dataclass(frozen=True)
class _Found:
    """What the answer asked to look for among the kept photos and videos, and what was found."""

    search: MediaSearch
    result: SearchResult


class Assistant:
    """Use case: answers a message addressed to the bot right away, from memories, plans and recent chat,
    and from a web search when the question needs fresh facts from outside (weather, news, opening hours).

    Messages that are not questions (a plan, a fact, a rule) get no answer here: the analyzer saves them with
    the burst and shows a ✍. A sent answer marks the question answered and is kept in the chat history.

    Asked for kept photos, the model first says what to look for; the album searches, and the model answers again
    with what was found and picks what to send. A reply to a kept photo may leave a note on it.
    """

    def __init__(
        self,
        router: ModelRouter,
        messenger: Messenger,
        family_chat_id: int,
        zone: ZoneInfo,
        features: Sequence[Feature] = (),
        memory_context: MemoryContext | None = None,
        album: Album | None = None,
        clock: Callable[[], datetime] = timezone.now,
    ) -> None:
        """`features` are the other parts wired into the bot: what they can do is all the answer may promise."""
        self._router = router
        self._messenger = messenger
        self._chat_id = family_chat_id
        self._zone = zone
        self._memory_context = memory_context or AllMemories()
        self._album = album
        self._clock = clock
        self._capabilities = all_capabilities((self, *features))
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
        found: _Found | None = None
        try:
            answer = self._ask(message, replying_to, now, found)
            if answer.media_search is not None and self._album is not None:
                # One search per question: a second media_search is ignored, so the loop always ends.
                found = _Found(answer.media_search, self._album.find(answer.media_search))
                answer = self._ask(message, replying_to, now, found)
        except (BudgetExceeded, OutOfFunds) as error:
            logger.warning("No answer, no AI budget: %s", error)
            self._send(message, self._notice(NO_BUDGET_REPLY, now))
            return
        except AIError as error:
            logger.warning("No answer, the AI call failed: %s", type(error).__name__)
            self._send(message, self._notice(FAILED_REPLY, now))
            return

        text = (answer.reply or "").strip()[:_MAX_ANSWER_LENGTH]
        if answer.erase_media:
            text = self._erase(message, text)
        chosen = self._chosen(answer, found)
        if chosen and text and self._album is not None and answer.media_delivery is MediaDelivery.POINT:
            sent_id = self._album.point(text, chosen, reply_to=message.message_id)
        else:
            sent_id = self._send(message, text)
            if chosen and self._album is not None:
                self._album.send(chosen, reply_to=message.message_id)
        # After the answer, so a failed note never holds it back; and even when the answer failed to go out.
        self._keep_note(message, answer)
        if sent_id is None:
            return
        logger.info("Answered message %s", message.message_id)
        try:
            with transaction.atomic():
                ChatMessage.objects.filter(pk=message.pk).update(answered_at=now)
                ChatMessage.objects.record_bot_message(self._chat_id, sent_id, text, now, reply_to=message.message_id)
        except DatabaseError:
            # The answer is out; the cost is a possible second reply from the burst, so say it loudly.
            logger.exception("Answer to message %s sent but not saved", message.message_id)

    def _ask(self, message: ChatMessage, replying_to: str | None, now: datetime, found: _Found | None) -> AnswerReply:
        state = FamilyState.load(self._chat_id, now, self._zone, self._memory_context)
        request = StructuredRequest(
            system=with_voice(_PROMPT),
            context="\n\n".join([section("What you can do", list(self._capabilities)), *state.lasting_sections()]),
            user=self._render(message, replying_to, state, found),
            schema=AnswerReply,
            max_tokens=_MAX_TOKENS,
            web_search=WebSearch(max_searches=_MAX_SEARCHES, timezone=self._zone.key),
        )
        return self._router.generate_structured(Task.ANSWER_QUESTION, request).value

    def _erase(self, message: ChatMessage, text: str) -> str:
        """Deletes the kept photo the message replies to, if the asker may; the answer says it is done only if so."""
        kept = self._album.kept(message.reply_to_message_id) if self._album and message.reply_to_message_id else None
        if kept is None:
            return text
        try:
            erased = self._album.erase(kept, message.author_telegram_id)
        except StoreFailed as error:
            logger.warning("Kept media of message %s not erased: %s", kept.message_id, error)
            return ERASE_FAILED_REPLY
        return text if erased else ERASE_NOT_ALLOWED_REPLY

    def _keep_note(self, message: ChatMessage, answer: AnswerReply) -> None:
        if not answer.media_note or message.reply_to_message_id is None or self._album is None:
            return
        try:
            if self._album.add_note(message.reply_to_message_id, answer.media_note):
                logger.info("Noted kept media of message %s", message.reply_to_message_id)
        except DatabaseError:
            logger.exception("Note on kept media of message %s not saved", message.reply_to_message_id)

    def _chosen(self, answer: AnswerReply, found: _Found | None) -> list[MediaItem]:
        """What the model picked to send, only from what was found: an id it made up sends nothing."""
        if found is None:
            return []
        by_id = {item.pk: item for item in found.result.items}
        picked = dict.fromkeys(media_id for media_id in answer.send_media if media_id in by_id)
        return [by_id[media_id] for media_id in picked][:MAX_MEDIA_SENT]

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

    def _render(self, message: ChatMessage, replying_to: str | None, state: FamilyState, found: _Found | None) -> str:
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
            # The saved row has what was read in a file; Telegram gives only the caption.
            asked.append(f"It replies to this message: {message_line(replied, zone)}")
        elif replying_to:
            asked.append(f"It replies to this message: {replying_to[:_MAX_REPLIED_LENGTH]}")
        kept = self._album.kept(message.reply_to_message_id) if self._album and message.reply_to_message_id else None
        if kept is not None:
            # Known even after the chat is deleted, so a note can be left on a photo from last year.
            asked.append(f"That message holds a kept photo or video: {self._album.lines([kept])[0]}")
            asked.append(f"Deleting it: {self._album.deleting_rule(message.author_telegram_id)}")
        sections = [
            *state.current_sections(),
            section("Recent chat", [message_line(m, zone) for m in reversed(earlier)]),
            section("The message to answer", asked),
        ]
        if found is not None and self._album is not None:
            sections.append(section("Kept photos and videos found", self._found_lines(found)))
        return "\n\n".join(sections)

    def _found_lines(self, found: _Found) -> list[str]:
        search = found.search
        days = ""
        if search.sent_from or search.sent_to:
            days = f", sent from {search.sent_from or 'the start'} to {search.sent_to or 'now'}"
        looked = f"You looked for: {', '.join(search.words) or 'anything'}{days}."
        result = found.result
        if not result.items:
            return [looked, "Nothing matched."]
        lines = [looked, *self._album.lines(result.matched)]
        if result.same_days:
            lines += ["From those days, but no word matched:", *self._album.lines(result.same_days)]
        return lines
