import logging
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import DatabaseError
from django.utils import timezone

from family_bot.ai.ports import AIError, StructuredRequest, Task
from family_bot.ai.prompts import with_voice
from family_bot.ai.router import ModelRouter
from family_bot.domain.jokes import JokeAnswer, JokePolicy
from family_bot.messaging.ports import DeliveryFailed, Messenger
from family_bot.models import ChatMessage, Joke, MediaItem
from family_bot.services.album import Album
from family_bot.services.chat_lines import local_time, message_line, section
from family_bot.services.family_state import FamilyState
from family_bot.services.memory_context import AllMemories, MemoryContext
from family_bot.services.retention import RAW_MESSAGE_RETENTION

logger = logging.getLogger(__name__)

_PROMPT = "joke_v1"
# A joke needs more of the conversation than the analyzer does: callbacks live further back.
RECENT_MESSAGES = 30
_MAX_JOKE_LENGTH = 500
# A photo from this week is still fresh in the chat: no memory yet.
_MEMORY_AGE = timedelta(days=7)
# Room for medium-effort thinking; the joke itself is one or two lines.
_MAX_TOKENS = 8000


class JokeTeller:
    """Use case: after a burst is read, maybe one joke as a reply.

    Code decides how often a joke is allowed (JokePolicy, checked before any AI call); the model decides whether
    this moment deserves one. Jokes are optional, so any failure just means no joke and is never retried.
    """

    def __init__(
        self,
        router: ModelRouter,
        messenger: Messenger,
        family_chat_id: int,
        zone: ZoneInfo,
        policy: JokePolicy,
        memory_context: MemoryContext | None = None,
        album: Album | None = None,
        clock: Callable[[], datetime] = timezone.now,
    ) -> None:
        """With an `album`, a joke may come with an old kept photo that fits the conversation."""
        self._router = router
        self._messenger = messenger
        self._chat_id = family_chat_id
        self._zone = zone
        self._policy = policy
        self._memory_context = memory_context or AllMemories()
        self._album = album
        self._clock = clock

    @property
    def capabilities(self) -> tuple[str, ...]:
        joke = ("joke in the chat now and then, when the moment is right",)
        photo = ("now and then, with a joke, bring up an old kept photo or video that fits the conversation",)
        return joke + photo if self._album is not None else joke

    def consider(self, burst: Sequence[ChatMessage]) -> Joke | None:
        """Sends a joke about this burst if the limits allow one and the model finds the moment. Returns it."""
        if not burst:
            return None
        now = self._clock()
        week_of_jokes = list(Joke.objects.filter(chat_id=self._chat_id, sent_at__gte=now - RAW_MESSAGE_RETENTION))
        authors = [message.author_telegram_id for message in burst]
        if not self._policy.allows(authors, [joke.sent_at for joke in week_of_jokes], now, self._zone):
            return None

        fitting = self._fitting(burst, week_of_jokes, now)
        request = StructuredRequest(
            system=with_voice(_PROMPT),
            user=self._render(burst, week_of_jokes, fitting, now),
            schema=JokeAnswer,
            max_tokens=_MAX_TOKENS,
        )
        try:
            answer = self._router.generate_structured(Task.JOKE, request).value
        except AIError as error:
            logger.warning("No joke, the AI call failed: %s", type(error).__name__)
            return None
        return self._send(answer, burst, fitting, now)

    def _fitting(self, burst: Sequence[ChatMessage], jokes: Sequence[Joke], now: datetime) -> list[MediaItem]:
        if self._album is None:
            return []
        brought_up = {joke.media_id for joke in jokes if joke.media_id is not None}
        return self._album.fitting([message.text for message in burst], now - _MEMORY_AGE, brought_up)

    def _send(
        self, answer: JokeAnswer, burst: Sequence[ChatMessage], fitting: Sequence[MediaItem], now: datetime
    ) -> Joke | None:
        text = (answer.joke or "").strip()
        if not text:
            return None
        if len(text) > _MAX_JOKE_LENGTH or answer.reply_to not in {message.message_id for message in burst}:
            # A joke must answer a message of this burst; anything else is a broken answer, not a joke.
            logger.warning("Joke dropped: too long or not a reply to this burst")
            return None
        # Only one it was shown: a made-up id brings up nothing, and the joke goes alone.
        photo = next((item for item in fitting if item.pk == answer.photo), None)
        if photo is not None and self._album is not None:
            sent_message_id = self._album.share(photo, text, reply_to=answer.reply_to)
            if sent_message_id is None:
                return None
        else:
            try:
                sent_message_id = self._messenger.send(self._chat_id, text, reply_to=answer.reply_to)
            except DeliveryFailed as error:
                logger.warning("Could not send the joke: %s", error)
                return None
        logger.info("Joke sent as a reply to message %s", answer.reply_to)
        try:
            return Joke.objects.create(
                chat_id=self._chat_id,
                text=text,
                reply_to_message_id=answer.reply_to,
                sent_message_id=sent_message_id,
                sent_at=now,
                media=photo,
            )
        except DatabaseError:
            # The joke is out, but the limits will not see it: loud, so it is noticed in the logs.
            logger.exception("Joke sent but not saved; the joke limits miss it")
            return None

    def _render(
        self, burst: Sequence[ChatMessage], jokes: Sequence[Joke], fitting: Sequence[MediaItem], now: datetime
    ) -> str:
        burst_ids = [message.pk for message in burst]
        earlier = (
            ChatMessage.objects.filter(chat_id=self._chat_id, sent_at__lte=burst[0].sent_at)
            .exclude(pk__in=burst_ids)
            .select_related("author")
            .order_by("-sent_at", "-message_id")[: max(RECENT_MESSAGES - len(burst), 0)]
        )
        zone = self._zone
        sections = [
            *FamilyState.load(self._chat_id, now, zone, self._memory_context).sections(),
            section("Your jokes this week", [f"- {local_time(j.sent_at, zone)}: {j.text}" for j in jokes]),
            section("Recent chat", [message_line(message, zone) for message in reversed(earlier)]),
            section("New messages", [message_line(message, zone, with_id=True) for message in burst]),
        ]
        if fitting and self._album is not None:
            sections.append(section("Kept photos that may fit", self._album.lines(fitting)))
        return "\n\n".join(sections)
