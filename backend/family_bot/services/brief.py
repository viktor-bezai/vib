import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from django.db.models import QuerySet
from django.utils import timezone

from family_bot.ai.ports import AIError, StructuredRequest, Task, WebSearch
from family_bot.ai.prompts import with_voice
from family_bot.ai.router import ModelRouter
from family_bot.domain.brief import BriefText, next_brief_at
from family_bot.domain.schedule import next_start
from family_bot.models import Event, MediaItem, Memory, Reminder
from family_bot.services.album import Album, ThisDay
from family_bot.services.chat_lines import section
from family_bot.services.family_state import FamilyState
from family_bot.services.memory_context import AllMemories, MemoryContext

logger = logging.getLogger(__name__)

_PROMPT = "write_brief_v1"
_MAX_TOKENS = 6000
# Telegram takes 4096 characters; a brief is read over coffee, not scrolled.
_MAX_TEXT_LENGTH = 3500
# Enough for weather and one or two more items; each search costs $0.01 plus the tokens of its results.
_MAX_SEARCHES = 4


@dataclass(frozen=True)
class Written:
    """A reminder's words. The brief's may bring a kept photo from this day, to go out right after it."""

    text: str
    memory: MediaItem | None = None
    memory_caption: str = ""


class MorningBrief:
    """Use case: the daily brief. What it holds (`brief_item` memories) and when it comes (a `brief_time` memory)
    are data the family changes in the chat; code keeps only the guardrails: one brief a day, a search cap, a plain fallback.

    It is sent as a `brief` reminder, so it shares the reminders' send-once path.
    """

    def __init__(
        self,
        router: ModelRouter,
        family_chat_id: int,
        zone: ZoneInfo,
        memory_context: MemoryContext | None = None,
        album: Album | None = None,
        clock: Callable[[], datetime] = timezone.now,
    ) -> None:
        """With an `album`, the brief may bring a kept photo from this day half a year or years ago."""
        self._router = router
        self._chat_id = family_chat_id
        self._zone = zone
        self._memory_context = memory_context or AllMemories()
        self._album = album
        self._clock = clock

    @property
    def capabilities(self) -> tuple[str, ...]:
        brief = (
            "send a morning brief every day with what the family put in it: plans, weather, news, anything from "
            "the web; in the chat they add, change or remove its items and change its time",
        )
        memories = (
            "now and then, after the brief, share a kept photo from this day half a year or years ago; the family "
            "can turn that off or ask for it less often in the chat",
        )
        return brief + memories if self._album is not None else brief

    def book(self) -> None:
        """Keeps exactly one future brief booked, at the time the family set; none while it has no items."""
        now = self._clock()
        briefs = Reminder.objects.filter(chat_id=self._chat_id, kind=Reminder.Kind.BRIEF)
        pending = briefs.filter(status=Reminder.Status.PENDING)
        send_at = Memory.objects.brief_schedule()
        if send_at is None:
            # A brief due right now too: this runs before the sender, and an empty brief is no brief.
            pending.update(status=Reminder.Status.CANCELLED)
            return
        # Only future ones: a brief already due is the sender's to send or skip.
        future = pending.filter(due_at__gt=now)
        due_at = next_brief_at(send_at, now, self._zone, self._last_sent_on(briefs))
        future.exclude(due_at=due_at).update(status=Reminder.Status.CANCELLED)
        # A time can come back after a change (8 -> 9 -> 8), and the table allows one brief per chat and time.
        brief, created = Reminder.objects.get_or_create(chat_id=self._chat_id, kind=Reminder.Kind.BRIEF, due_at=due_at)
        if not created and brief.status == Reminder.Status.CANCELLED:
            brief.status = Reminder.Status.PENDING
            brief.save(update_fields=("status",))

    def _last_sent_on(self, briefs: QuerySet) -> date | None:
        """The day the last brief went out, or was given up on; either way the family should not get a second."""
        done = briefs.exclude(status__in=(Reminder.Status.PENDING, Reminder.Status.CANCELLED))
        last = done.order_by("-due_at").values_list("due_at", flat=True).first()
        return last.astimezone(self._zone).date() if last else None

    def write(self) -> Written:
        """The brief's words. When the AI fails, today's plans go out plain: the brief must not be lost to it."""
        now = self._clock()
        plans = self._todays_plans(now)
        this_day = self._album.from_this_day(now.astimezone(self._zone).date()) if self._album else []
        request = StructuredRequest(
            system=with_voice(_PROMPT),
            user=self._render(now, plans, this_day),
            schema=BriefText,
            max_tokens=_MAX_TOKENS,
            web_search=WebSearch(max_searches=_MAX_SEARCHES, timezone=self._zone.key),
        )
        try:
            brief = self._router.generate_structured(Task.WRITE_BRIEF, request).value
        except AIError as error:
            logger.warning("Brief goes out plain, the AI call failed: %s", type(error).__name__)
            return Written(_plain(plans))
        text = brief.text.strip()[:_MAX_TEXT_LENGTH] or _plain(plans)
        # Only one it was shown: an id the model made up shares nothing.
        memory = next((day.item for day in this_day if day.item.pk == brief.memory_photo), None)
        caption = (brief.memory_caption or "").strip()
        return Written(text, memory, caption) if memory is not None and caption else Written(text)

    def share_memory(self, written: Written, brief_message_id: int | None) -> None:
        """Sends the photo the brief brought, as a reply to it. A photo that fails is only a memory missed."""
        if written.memory is not None and self._album is not None:
            self._album.share(written.memory, written.memory_caption, reply_to=brief_message_id)

    def _todays_plans(self, now: datetime) -> list[str]:
        """Today's plans and the reminders someone asked for today, worked out here: a model reading RRULEs
        or a list of all reminders can miss one."""
        today_start = now.astimezone(self._zone).replace(hour=0, minute=0, second=0, microsecond=0)
        today = today_start.date()
        plans = []
        for event in Event.objects.upcoming(self._chat_id, today):
            start = next_start(event.starts_on, event.starts_at, event.recurrence, today_start, self._zone)
            if start is not None and start.date() == today:
                at = f"{event.starts_at:%H:%M} " if event.starts_at else ""
                plans.append((event.starts_at is not None, at, event.title))
        for reminder in Reminder.objects.pending_custom(self._chat_id):
            due = reminder.due_at.astimezone(self._zone)
            if due.date() == today:
                plans.append((True, f"{due:%H:%M} ", reminder.text))
        # Plans with no time first, then by time.
        return [f"{at}{title}" for _, at, title in sorted(plans)]

    def _render(self, now: datetime, plans: list[str], this_day: list[ThisDay]) -> str:
        state = FamilyState.load(self._chat_id, now, self._zone, self._memory_context)
        items = [f"- {memory.text}" for memory in state.memories if memory.kind == Memory.Kind.BRIEF_ITEM]
        sections = [
            *state.sections(),
            section("Today's plans", [f"- {plan}" for plan in plans]),
            section("What the brief holds", items),
        ]
        if self._album is not None:
            lines = self._album.lines([day.item for day in this_day])
            sections.append(
                section(
                    "Kept photos from this day",
                    [f"- {day.ago}, {line.removeprefix('- ')}" for day, line in zip(this_day, lines, strict=True)],
                )
            )
        return "\n\n".join(sections)


def _plain(plans: list[str]) -> str:
    if not plans:
        return "☀️ Сегодня планов нет."
    return "☀️ Сегодня:\n" + "\n".join(f"- {plan}" for plan in plans)
