import logging
from collections.abc import Callable, Sequence
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import DatabaseError, transaction
from django.utils import timezone

from family_bot.ai.ports import AIError, StructuredRequest, Task
from family_bot.ai.prompts import with_voice
from family_bot.ai.router import ModelRouter
from family_bot.domain.reminders import ReminderText
from family_bot.domain.schedule import next_start
from family_bot.messaging.ports import DeliveryFailed, Messenger
from family_bot.models import ChatMessage, FamilyMember, Reminder
from family_bot.services.brief import MorningBrief, Written
from family_bot.services.chat_lines import local_time, section
from family_bot.services.family_state import FamilyState
from family_bot.services.memory_context import AllMemories, MemoryContext

logger = logging.getLogger(__name__)

_PROMPT = "write_reminder_v1"
_MAX_TOKENS = 4000
_MAX_TEXT_LENGTH = 1000
# Covers a deploy or a restart. Older reminders are skipped: "через час" sent two hours late only confuses.
LATE_LIMIT = timedelta(minutes=30)
# Sending starts at most LATE_LIMIT after the due time; a reminder still `sending` this much later was left by a crash.
STUCK_AFTER = timedelta(minutes=10)
# Telegram refused it this many times: give up, so a broken message does not retry every tick.
MAX_ATTEMPTS = 3


class ReminderSender:
    """Use case: sends due reminders, each exactly once (pending -> sending -> sent).

    A reminder is marked `sending` before the Telegram call, so a crash can never send it twice; one left in
    `sending` becomes `failed` and shows in the admin. The AI writes the words; when it cannot, the plain saved
    text goes out, because a reminder must never be lost to the AI.
    """

    def __init__(
        self,
        router: ModelRouter,
        messenger: Messenger,
        family_chat_id: int,
        zone: ZoneInfo,
        brief: MorningBrief,
        memory_context: MemoryContext | None = None,
        clock: Callable[[], datetime] = timezone.now,
    ) -> None:
        """`brief` writes the morning brief, which goes out as a `brief` reminder."""
        self._router = router
        self._messenger = messenger
        self._chat_id = family_chat_id
        self._zone = zone
        self._brief = brief
        self._memory_context = memory_context or AllMemories()
        self._clock = clock
        # Words already written for a reminder Telegram refused, so a retry does not pay for them again.
        # In memory on purpose: after a restart one more AI call is fine.
        self._written: dict[int, Written] = {}

    @property
    def capabilities(self) -> tuple[str, ...]:
        return (
            "remind the family before their plans, and at a set time when someone asks; "
            "the family can tell you when and how to remind",
        )

    def send_due(self) -> None:
        now = self._clock()
        self._fail_stuck(now)
        for reminder_id in list(Reminder.objects.due(self._chat_id, now).values_list("pk", flat=True)):
            reminder = self._claim(reminder_id, now)
            if reminder is not None:
                self._send(reminder, now)

    def _fail_stuck(self, now: datetime) -> None:
        for reminder in Reminder.objects.stuck_sending(self._chat_id, now - LATE_LIMIT - STUCK_AFTER):
            # Telegram may or may not have shown it; failed is the honest state, and it is never resent.
            logger.error("Reminder %s was left sending by a crash; marked failed", reminder.pk)
            self._finish(reminder, Reminder.Status.FAILED, now)

    def _claim(self, reminder_id: int, now: datetime) -> Reminder | None:
        """Moves one due reminder to `sending`, or skips it when it is too late. None when there is nothing to send."""
        with transaction.atomic():
            reminder = (
                Reminder.objects.select_for_update(skip_locked=True)
                .filter(pk=reminder_id, status=Reminder.Status.PENDING)
                .first()
            )
            if reminder is None:
                return None
            if now - reminder.due_at > LATE_LIMIT:
                logger.warning("Reminder %s skipped: due %s, too late to send", reminder.pk, reminder.due_at)
                self._finish(reminder, Reminder.Status.SKIPPED, now)
                return None
            reminder.status = Reminder.Status.SENDING
            reminder.attempts += 1
            reminder.save(update_fields=("status", "attempts"))
            return reminder

    def _send(self, reminder: Reminder, now: datetime) -> None:
        written = self._written.pop(reminder.pk, None) or self._words(reminder, now)
        text = written.text
        try:
            sent_id = self._messenger.send(self._chat_id, text)
        except DeliveryFailed as error:
            logger.warning("Reminder %s not delivered (try %d): %s", reminder.pk, reminder.attempts, error)
            if reminder.attempts >= MAX_ATTEMPTS:
                self._finish(reminder, Reminder.Status.FAILED, now)
            else:
                self._written[reminder.pk] = written
                reminder.status = Reminder.Status.PENDING
                reminder.save(update_fields=("status",))
            return
        try:
            with transaction.atomic():
                reminder.sent_at = now
                reminder.sent_message_id = sent_id
                reminder.save(update_fields=("sent_at", "sent_message_id"))
                ChatMessage.objects.record_bot_message(self._chat_id, sent_id, text, now)
                self._finish(reminder, Reminder.Status.SENT, now)
        except DatabaseError:
            # It stays `sending`, so it is failed later and never sent again.
            logger.exception("Reminder %s sent but not saved", reminder.pk)
        else:
            logger.info("Reminder %s sent", reminder.pk)
        if reminder.kind == Reminder.Kind.BRIEF:
            # After the brief, as a reply to it; even when its save failed, as the brief itself is out.
            self._brief.share_memory(written, sent_id)

    def _finish(self, reminder: Reminder, status: Reminder.Status, now: datetime) -> None:
        """Sets a final state (sent, skipped or failed) and books the event's next reminder."""
        reminder.status = status
        reminder.save(update_fields=("status",))
        self._book_next(reminder, now)

    def _book_next(self, reminder: Reminder, now: datetime) -> None:
        """A repeating plan keeps its reminders coming; a one-time plan simply books nothing more."""
        event = reminder.event
        if event is not None and event.status == event.Status.ACTIVE:
            Reminder.objects.book_for_event(event, now, self._zone)

    def _words(self, reminder: Reminder, now: datetime) -> Written:
        if reminder.kind == Reminder.Kind.BRIEF:
            return self._brief.write()
        people = list(self._people(reminder))
        request = StructuredRequest(
            system=with_voice(_PROMPT),
            user=self._render(reminder, people, now),
            schema=ReminderText,
            max_tokens=_MAX_TOKENS,
        )
        try:
            text = self._router.generate_structured(Task.WRITE_REMINDER, request).value.text.strip()
        except AIError as error:
            logger.warning("Reminder %s goes out plain, the AI call failed: %s", reminder.pk, type(error).__name__)
            text = ""
        return Written(_with_tags(text[:_MAX_TEXT_LENGTH] or self._plain(reminder), people))

    def _people(self, reminder: Reminder) -> list[FamilyMember]:
        people = reminder.event.people if reminder.event else reminder.people
        return list(people.filter(is_active=True))

    def _when(self, reminder: Reminder) -> str:
        """When the plan starts, as both the prompt and the plain text show it."""
        event = reminder.event
        start = next_start(event.starts_on, event.starts_at, event.recurrence, reminder.due_at, self._zone)
        if start is None:
            return "start unknown"
        return local_time(start, self._zone) if event.starts_at else f"{start:%Y-%m-%d} (no time set)"

    def _plain(self, reminder: Reminder) -> str:
        if reminder.event is None:
            return f"⏰ {reminder.text}"
        return f"⏰ {reminder.event.title}, {self._when(reminder)}"

    def _render(self, reminder: Reminder, people: Sequence[FamilyMember], now: datetime) -> str:
        if reminder.event is None:
            what = f"Someone asked to be reminded: {reminder.text}"
        else:
            what = f"Plan: {reminder.event.title}, starts {self._when(reminder)}"
        names = ", ".join(person.display_name for person in people) or "the whole family"
        return "\n\n".join(
            [
                *FamilyState.load(self._chat_id, now, self._zone, self._memory_context).sections(),
                section("The reminder to write", [what, f"For: {names}"]),
            ]
        )


def _with_tags(text: str, people: Sequence[FamilyMember]) -> str:
    """Tags anyone the text left out: a tag is what makes their phone buzz."""
    tags = [f"@{person.telegram_username}" for person in people]
    missing = [tag for tag in tags if tag.casefold() not in text.casefold()]
    return " ".join([text, *missing]) if missing else text
