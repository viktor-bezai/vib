import logging
import operator
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from functools import reduce
from zoneinfo import ZoneInfo

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import F, QuerySet

from family_bot.domain.answers import MediaSearch
from family_bot.domain.media import MediaKind
from family_bot.messaging.ports import DeliveryFailed, Messenger, OutgoingMedia, PointTarget
from family_bot.models import MediaItem
from family_bot.services.chat_lines import local_time

logger = logging.getLogger(__name__)

# What the answer may choose from: enough for "all of the trip", small enough to keep the prompt cheap.
MAX_FOUND = 20
# A picture of a school schedule reads as a page of text; this is enough to tell what it shows.
_MAX_DESCRIPTION = 300
# A note is kept for good and goes into later prompts: a line, not a story.
MAX_NOTE_LENGTH = 300
# Stems Russian words, so "выпускной" finds "на выпускном".
_LANGUAGE = "russian"


class Album:
    """Use case: finds the family's kept photos and videos, sends them to the chat again, and keeps the notes the
    family adds to them (docs/PLAN.md 1.6). MediaKeeper keeps them; this brings them back.
    """

    def __init__(self, messenger: Messenger, family_chat_id: int, zone: ZoneInfo) -> None:
        self._messenger = messenger
        self._chat_id = family_chat_id
        # Days in a search are the family's days.
        self._zone = zone

    @property
    def capabilities(self) -> tuple[str, ...]:
        return (
            "find kept photos and videos by what is in them, their caption, their notes, who sent them or when, "
            "and show where they are in the chat, or send copies when asked",
            "save a note on a kept photo or video when someone replies to it and tells you who is in it, where or "
            "what it was, so it is found by that later",
        )

    def find(self, search: MediaSearch) -> list[MediaItem]:
        """The best matches, best first; by date alone, the newest first."""
        items = MediaItem.objects.filter(chat_id=self._chat_id).select_related("author")
        if search.sent_from is not None:
            items = items.filter(sent_at__gte=self._start_of(search.sent_from))
        if search.sent_to is not None:
            items = items.filter(sent_at__lt=self._start_of(search.sent_to + timedelta(days=1)))
        words = [word.strip() for word in search.words if word.strip()]
        return list((self._matching(items, words) if words else items.order_by("-sent_at"))[:MAX_FOUND])

    def kept(self, message_id: int) -> MediaItem | None:
        """The photo or video a message holds, if one was kept."""
        return MediaItem.objects.filter(chat_id=self._chat_id, message_id=message_id).select_related("author").first()

    def lines(self, items: Sequence[MediaItem]) -> list[str]:
        """How the AI sees each one: its id to choose it by, and everything it can be told apart by."""
        return [self._line(item) for item in items]

    def add_note(self, message_id: int, note: str) -> bool:
        """Adds a note to the photo or video of that message. False when that message kept none, or already has
        this note (an answer tried again must not note twice)."""
        # One line each: notes are kept one a line.
        note = " ".join(note.split())[:MAX_NOTE_LENGTH]
        item = self.kept(message_id)
        if item is None or not note or note in item.notes.splitlines():
            return False
        item.notes = f"{item.notes}\n{note}" if item.notes else note
        item.save(update_fields=("notes", "updated_at"))
        return True

    def send(self, items: Sequence[MediaItem], reply_to: int | None = None) -> bool:
        media = [OutgoingMedia(file_id=item.telegram_file_id, kind=MediaKind(item.kind)) for item in items]
        try:
            self._messenger.send_media(self._chat_id, media, reply_to=reply_to)
        except DeliveryFailed as error:
            # A new bot token breaks every Telegram id; then the copies in the bucket are what is left.
            logger.warning("Could not send %d kept photos or videos: %s", len(media), error)
            return False
        return True

    def point(self, text: str, items: Sequence[MediaItem], reply_to: int | None = None) -> int | None:
        """Sends `text` pointing to where the photos are in the chat, so nothing is sent twice. Those it cannot
        point to (deleted from the chat, or a chat without links) go as copies. Returns the text's message id."""
        targets = [PointTarget(item.message_id, self._label(item)) for item in items]
        try:
            pointed = self._messenger.point(self._chat_id, text, targets, reply_to=reply_to)
        except DeliveryFailed as error:
            logger.warning("Could not point to %d kept photos or videos: %s", len(items), error)
            return None
        sent_id = pointed.message_id
        if sent_id is None:
            sent_id = self._send_text(text, reply_to)
        copies = [item for item in items if item.message_id in pointed.unreachable]
        if copies:
            self.send(copies, reply_to=reply_to)
        return sent_id

    def _send_text(self, text: str, reply_to: int | None) -> int | None:
        try:
            return self._messenger.send(self._chat_id, text, reply_to=reply_to)
        except DeliveryFailed as error:
            logger.warning("Could not send the line for kept photos: %s", error)
            return None

    def _matching(self, items: QuerySet, words: list[str]) -> QuerySet:
        # Any word may match: "выпускной Лиза" also finds a photo only noted "Лиза".
        query = reduce(operator.or_, (SearchQuery(word, config=_LANGUAGE) for word in words))
        vector = SearchVector("caption", "notes", "description", "author__display_name", config=_LANGUAGE)
        return (
            items.annotate(found=vector)
            .filter(found=query)
            .annotate(rank=SearchRank(F("found"), query))
            .order_by("-rank", "-sent_at")
        )

    def _label(self, item: MediaItem) -> str:
        # Short enough to sit in a row of links, and two photos of one day still differ.
        return f"{item.sent_at.astimezone(self._zone):%d.%m.%Y %H:%M}"

    def _start_of(self, day: date) -> datetime:
        return datetime.combine(day, time.min, tzinfo=self._zone)

    def _line(self, item: MediaItem) -> str:
        who = item.author.display_name if item.author else "someone"
        parts = [
            f"- id {item.pk}: {MediaKind(item.kind).label.lower()}, {local_time(item.sent_at, self._zone)}, "
            f"sent by {who}"
        ]
        if item.caption:
            parts.append(f"caption: {item.caption}")
        if item.notes:
            parts.append(f"notes: {' / '.join(item.notes.splitlines())}")
        if item.description:
            parts.append(f"what is in it: {item.description[:_MAX_DESCRIPTION]}")
        return "; ".join(parts)
