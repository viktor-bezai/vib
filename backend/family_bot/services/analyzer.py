import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from django.db import DatabaseError, transaction
from django.db.models import F, Q
from django.utils import timezone

from family_bot.actions import ActionContext, ActionRejected, Outcome, apply_action, capabilities
from family_bot.ai.ports import AIError, BudgetExceeded, OutOfFunds, ProviderUnavailable, StructuredRequest, Task
from family_bot.ai.prompts import load_prompt
from family_bot.ai.router import ModelRouter
from family_bot.domain.actions import Action, BurstAnalysis
from family_bot.domain.burst import CONTEXT_MESSAGES, MAX_BURST_MESSAGES, is_quiet
from family_bot.messaging.ports import DeliveryFailed, Messenger
from family_bot.models import ChatMessage, Reminder
from family_bot.services.burst_prompt import BurstSnapshot, render
from family_bot.services.confirmations import ConfirmationWriter
from family_bot.services.family_state import FamilyState
from family_bot.services.memory_context import AllMemories, MemoryContext

logger = logging.getLogger(__name__)

SAVED_REACTION = "✍"
_PROMPT = "analyze_burst_v1"
# Room for low-effort thinking plus a long list of actions; a typical answer is a few hundred tokens.
_MAX_TOKENS = 4000
# A fixed text: the AI is what is missing. Messages wait 7 days, so plans said now can still be read later.
NO_BUDGET_NOTICE = (
    "Деньги на ИИ закончились, так что новые планы из чата пока не сохраняю. "
    "Сообщения подожду неделю: если деньги появятся, прочитаю их. Напоминания о старых планах придут."
)
# Once a day is enough to be noticed, and not so often that it fills the chat.
NOTICE_GAP = timedelta(hours=24)


class BurstAnalyzer:
    """Use case: when the chat goes quiet, one AI call reads the new messages and its actions are applied.

    All state is in the database (`ChatMessage.analyzed_at`), so a restart loses nothing. Each action is checked
    by its handler (command pattern, actions/registry.py), and a bad one is skipped without stopping the rest.
    """

    def __init__(
        self,
        router: ModelRouter,
        messenger: Messenger,
        family_chat_id: int,
        zone: ZoneInfo,
        confirmations: ConfirmationWriter,
        memory_context: MemoryContext | None = None,
        clock: Callable[[], datetime] = timezone.now,
    ) -> None:
        self._router = router
        self._messenger = messenger
        self._chat_id = family_chat_id
        self._zone = zone
        self._confirmations = confirmations
        self._memory_context = memory_context or AllMemories()
        self._clock = clock

    @property
    def capabilities(self) -> tuple[str, ...]:
        return capabilities()

    def analyze_next_burst(self) -> list[ChatMessage]:
        """Analyzes the waiting burst if the chat is quiet. Returns the messages read, or [] when none were."""
        burst = list(ChatMessage.objects.awaiting_analysis(self._chat_id).select_related("author")[:MAX_BURST_MESSAGES])
        now = self._clock()
        if not burst or not is_quiet(ChatMessage.objects.last_activity(self._chat_id), now):
            return []

        request = StructuredRequest(
            system=load_prompt(_PROMPT),
            user=render(self._snapshot(burst, now)),
            schema=BurstAnalysis,
            max_tokens=_MAX_TOKENS,
        )
        try:
            analysis = self._router.generate_structured(Task.ANALYZE_BURST, request).value
        except (BudgetExceeded, OutOfFunds) as error:
            # The messages wait; they are read once money is there, or deleted after 7 days.
            logger.warning("Burst not analyzed, no AI budget: %s", error)
            self._say_no_budget(now)
            return []
        except ProviderUnavailable as error:
            logger.warning("Burst not analyzed, AI unavailable, will try again: %s", error)
            return []
        except AIError as error:
            # A broken or refused answer is billed, so it counts toward giving up on this burst.
            self._count_failure(burst, error)
            return []

        try:
            applied = self._apply(burst, analysis.actions, now)
        except Exception as error:
            # A bug in a handler must not make the same burst (and its AI call) repeat forever.
            logger.exception("Burst actions failed")
            self._count_failure(burst, error)
            return []
        self._show(applied.outcomes)
        self._say_not_done(applied.not_done)
        return burst

    def _snapshot(self, burst: Sequence[ChatMessage], now: datetime) -> BurstSnapshot:
        earlier = (
            ChatMessage.objects.filter(chat_id=self._chat_id, sent_at__lte=burst[0].sent_at)
            .exclude(pk__in=[message.pk for message in burst])
            .select_related("author")
            .order_by("-sent_at", "-message_id")[:CONTEXT_MESSAGES]
        )
        reminders = Reminder.objects.sent_as(
            self._chat_id, {m.reply_to_message_id for m in burst if m.reply_to_message_id}
        )
        by_sent_id = {reminder.sent_message_id: reminder for reminder in reminders}
        replied = {
            m.message_id: by_sent_id[m.reply_to_message_id] for m in burst if m.reply_to_message_id in by_sent_id
        }
        return BurstSnapshot(
            state=FamilyState.load(self._chat_id, now, self._zone, self._memory_context),
            context=list(reversed(earlier)),
            burst=burst,
            replied_reminders=replied,
        )

    @transaction.atomic
    def _apply(self, burst: Sequence[ChatMessage], actions: Sequence[Action], now: datetime) -> "_Applied":
        context = ActionContext(
            chat_id=self._chat_id, now=now, zone=self._zone, messages={m.message_id: m for m in burst}
        )
        outcomes = []
        not_done: list[Action] = []
        for action in actions:
            try:
                # A savepoint per action, so a rejected one leaves nothing half-written.
                with transaction.atomic():
                    outcomes.append(apply_action(action, context))
            except ActionRejected as reason:
                logger.warning("Rejected %s from message %s: %s", action.type, action.message_id, reason)
                not_done.append(action)
            except DatabaseError as error:
                # The savepoint undid only this action; a constraint it breaks would break it on every retry too.
                logger.error("Skipped %s from message %s: %s", action.type, action.message_id, type(error).__name__)
                not_done.append(action)
        # A message edited during the call keeps waiting: its new text is read in the next burst.
        read = Q()
        for message in burst:
            read |= Q(pk=message.pk, text=message.text)
        ChatMessage.objects.filter(read).update(analyzed_at=now)
        logger.info("Analyzed %d messages: %d actions, %d applied", len(burst), len(actions), len(outcomes))
        return _Applied(outcomes, not_done)

    def _say_no_budget(self, now: datetime) -> None:
        """Tells the family once a day. The bot's own messages are kept, so a restart does not say it again."""
        # The text is the key: after a change of wording, the new text goes out once more, which is fine.
        said = ChatMessage.objects.filter(
            chat_id=self._chat_id, from_bot=True, text=NO_BUDGET_NOTICE, sent_at__gte=now - NOTICE_GAP
        )
        if said.exists():
            return
        try:
            sent_id = self._messenger.send(self._chat_id, NO_BUDGET_NOTICE)
        except DeliveryFailed as error:
            logger.warning("Could not say the budget is out: %s", error)
            return
        try:
            ChatMessage.objects.record_bot_message(self._chat_id, sent_id, NO_BUDGET_NOTICE, now)
        except DatabaseError:
            # Said but not kept, so it may be said again on the next tick: loud, so it is noticed.
            logger.exception("Budget notice sent but not saved")

    def _count_failure(self, burst: Sequence[ChatMessage], error: Exception) -> None:
        ChatMessage.objects.filter(pk__in=[message.pk for message in burst]).update(
            analysis_attempts=F("analysis_attempts") + 1
        )
        attempts = max(message.analysis_attempts for message in burst) + 1
        if attempts >= ChatMessage.MAX_ANALYSIS_ATTEMPTS:
            logger.error("Burst of %d messages gave up after %d tries: %s", len(burst), attempts, type(error).__name__)
        else:
            logger.warning("Burst of %d messages failed (try %d): %s", len(burst), attempts, type(error).__name__)

    def _show(self, outcomes: Sequence[Outcome]) -> None:
        """Runs after the commit. A failed reaction or reply is logged; what was saved stays saved."""
        saved = dict.fromkeys(o.saved_message_id for o in outcomes if o.saved_message_id is not None)
        for message_id in saved:
            self._deliver(self._messenger.react, self._chat_id, message_id, SAVED_REACTION)
        answered = ChatMessage.objects.by_message_id(
            self._chat_id, [o.reply_to for o in outcomes if o.reply and o.reply_to]
        )
        for outcome in outcomes:
            if outcome.reply:
                text = self._confirmations.write(outcome.reply, answered.get(outcome.reply_to))
                self._deliver(self._messenger.send, self._chat_id, text, outcome.reply_to)

    def _say_not_done(self, actions: Sequence[Action]) -> None:
        """A plain text, not the AI's: the family must see what was not saved, even when the AI is what failed."""
        if actions:
            self._deliver(self._messenger.send, self._chat_id, not_done_notice(actions), actions[0].message_id)

    def _deliver(self, send: Callable[..., object], *args: object) -> None:
        try:
            send(*args)
        except DeliveryFailed as error:
            logger.warning("Could not show an outcome in the chat: %s", error)


@dataclass(frozen=True)
class _Applied:
    outcomes: list[Outcome]
    # Actions a check refused or the database could not save: the family is told, or the plan is silently lost.
    not_done: list[Action]


def not_done_notice(actions: Sequence[Action]) -> str:
    what = "; ".join(dict.fromkeys(action.summary() for action in actions))
    return f"Не получилось записать: {what}. Скажи ещё раз, чуть по-другому."
