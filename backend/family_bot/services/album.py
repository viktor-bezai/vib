import logging
import operator
import re
from collections.abc import Sequence
from datetime import date, datetime, time, timedelta
from functools import reduce
from typing import NamedTuple
from zoneinfo import ZoneInfo

from django.contrib.postgres.search import SearchQuery, SearchRank, SearchVector
from django.db.models import F, Min, Q, QuerySet

from family_bot.domain.answers import MediaSearch
from family_bot.domain.media import MediaKind, memory_days
from family_bot.messaging.ports import DeliveryFailed, Messenger, OutgoingMedia, PointTarget
from family_bot.models import FamilyMember, MediaItem
from family_bot.services.chat_lines import local_time
from family_bot.services.media_keeper import erase_media
from family_bot.storage.ports import MediaStore

logger = logging.getLogger(__name__)

# What the answer may choose from: enough for "all of the trip", small enough to keep the prompt cheap.
MAX_FOUND = 20
# A picture of a school schedule reads as a page of text; this is enough to tell what it shows.
_MAX_DESCRIPTION = 300
# A note is kept for good and goes into later prompts: a line, not a story.
MAX_NOTE_LENGTH = 300
# Telegram shows at most 1024 characters under a photo.
MAX_CAPTION_LENGTH = 1000
# Photos from this day the brief may choose from; a busy day long ago still makes a short list.
MAX_FROM_THIS_DAY = 10
# Photos a joke may choose from: a few strong matches, not a gallery.
MAX_FITTING = 5
# Words shorter than this are mostly "это", "как", "ну": they would match half the album.
_MIN_WORD_LENGTH = 4
_MAX_WORDS = 40
# Stems Russian words, so "выпускной" finds "на выпускном".
_LANGUAGE = "russian"


class SearchResult(NamedTuple):
    """What a search found: what fits all of it, and, when it names days, the rest of those days.

    The days are the stronger signal: "фото с лета" may come with the word "лето", which no caption says,
    and the summer photos must still be found. The model sees the two apart and picks what fits.
    """

    matched: list[MediaItem]
    same_days: list[MediaItem]

    @property
    def items(self) -> list[MediaItem]:
        return [*self.matched, *self.same_days]


class ThisDay(NamedTuple):
    """A kept photo from this day long ago, and how long ago ("1 year ago")."""

    ago: str
    item: MediaItem


class Album:
    """Use case: finds the family's kept photos and videos, sends them to the chat again, and keeps the notes the
    family adds to them (docs/PLAN.md 1.6). MediaKeeper keeps them; this brings them back.
    """

    def __init__(
        self,
        messenger: Messenger,
        family_chat_id: int,
        zone: ZoneInfo,
        store: MediaStore | None = None,
        owner_user_id: int | None = None,
    ) -> None:
        """`owner_user_id` is the one person who may delete a kept photo; with no `store` or owner, no one may."""
        self._messenger = messenger
        self._chat_id = family_chat_id
        # Days in a search are the family's days.
        self._zone = zone
        self._store = store
        self._owner_user_id = owner_user_id if store is not None else None

    @property
    def capabilities(self) -> tuple[str, ...]:
        return (
            "find kept photos and videos by what is in them, their caption, their notes, who sent them or when, "
            "and show where they are in the chat, or send copies when asked",
            "save a note on a kept photo or video when someone replies to it and tells you who is in it, where or "
            "what it was, so it is found by that later",
            *(
                (
                    "delete a kept photo or video for good, from storage, when the one person allowed replies to it "
                    "and asks; the message in the chat stays, it is theirs to delete",
                )
                if self._owner_user_id is not None
                else ()
            ),
        )

    def deleting_rule(self, asker_id: int | None) -> str:
        """Who may delete kept photos, as the answer must know it before it promises anything."""
        if self._owner_user_id is None:
            return "No one may delete kept photos through you."
        if asker_id is not None and asker_id == self._owner_user_id:
            return "The asker may delete it."
        owner = FamilyMember.objects.filter(telegram_user_id=self._owner_user_id).first()
        return f"Only {owner.display_name if owner else 'the bot owner'} may delete it; the asker may not."

    def erase(self, item: MediaItem, asker_id: int | None) -> bool:
        """Deletes a kept photo for good, its copy in the bucket first, when the asker (a Telegram user id, as
        Telegram gave it) is the one allowed.

        Raises StoreFailed when the bucket refuses; then the row stays, so nothing is half deleted.
        """
        if self._store is None or asker_id is None or asker_id != self._owner_user_id:
            return False
        erase_media(item, self._store)
        logger.info("Erased kept media of message %s, as its owner asked", item.message_id)
        return True

    def find(self, search: MediaSearch) -> SearchResult:
        """The best matches, best first; by date alone, the newest first. At most MAX_FOUND in all."""
        items = MediaItem.objects.filter(chat_id=self._chat_id).select_related("author")
        if search.sent_from is not None:
            items = items.filter(sent_at__gte=self._start_of(search.sent_from))
        if search.sent_to is not None:
            items = items.filter(sent_at__lt=self._start_of(search.sent_to + timedelta(days=1)))
        words = [word.strip() for word in search.words if word.strip()]
        if not words:
            return SearchResult(matched=list(items.order_by("-sent_at")[:MAX_FOUND]), same_days=[])
        matched = list(self._matching(items, words)[:MAX_FOUND])
        if search.sent_from is None and search.sent_to is None:
            return SearchResult(matched=matched, same_days=[])
        rest = items.exclude(pk__in=[item.pk for item in matched]).order_by("-sent_at")
        return SearchResult(matched=matched, same_days=list(rest[: MAX_FOUND - len(matched)]))

    def from_this_day(self, today: date) -> list[ThisDay]:
        """Kept photos and videos from this day half a year and whole years ago, the newest first."""
        kept = MediaItem.objects.filter(chat_id=self._chat_id)
        first = kept.aggregate(first=Min("sent_at"))["first"]
        if first is None:
            return []
        days = memory_days(today, first.astimezone(self._zone).date())
        if not days:
            return []
        on_those_days = reduce(
            operator.or_,
            (Q(sent_at__gte=self._start_of(day), sent_at__lt=self._start_of(day + timedelta(days=1))) for day in days),
        )
        # A round video has no caption, and a memory needs its line.
        items = (
            kept.filter(on_those_days)
            .exclude(kind=MediaKind.ROUND_VIDEO)
            .select_related("author")
            .order_by("-sent_at")[:MAX_FROM_THIS_DAY]
        )
        return [ThisDay(days[item.sent_at.astimezone(self._zone).date()], item) for item in items]

    def fitting(self, texts: Sequence[str], sent_before: datetime, leave_out: set[int]) -> list[MediaItem]:
        """Kept photos and videos that match what is said, best first; a joke may bring one up. `sent_before` keeps
        out the ones still fresh in the chat, `leave_out` the ones already brought up."""
        words = {
            word
            for text in texts
            for word in re.findall(r"\w+", text.casefold())
            if len(word) >= _MIN_WORD_LENGTH and not word.isdigit()
        }
        if not words:
            return []
        items = (
            MediaItem.objects.filter(chat_id=self._chat_id, sent_at__lt=sent_before)
            .exclude(kind=MediaKind.ROUND_VIDEO)
            .exclude(pk__in=leave_out)
            .select_related("author")
        )
        return list(self._matching(items, sorted(words)[:_MAX_WORDS])[:MAX_FITTING])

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

    def share(self, item: MediaItem, caption: str, reply_to: int | None = None) -> int | None:
        """Sends a copy of one kept photo with a line under it: the bot brings it up itself, so it shows in full.
        Returns the new message's id, or None when it could not be sent."""
        media = OutgoingMedia(item.telegram_file_id, MediaKind(item.kind), caption=caption[:MAX_CAPTION_LENGTH] or None)
        try:
            sent = self._messenger.send_media(self._chat_id, [media], reply_to=reply_to)
        except DeliveryFailed as error:
            logger.warning("Could not share kept media of message %s: %s", item.message_id, error)
            return None
        return sent[0] if sent else None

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
