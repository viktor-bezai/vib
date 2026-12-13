from family_bot.actions.base import ActionContext, ActionRejected, Outcome, Reply, required_text
from family_bot.domain.actions import Forget, ListRules, Remember
from family_bot.domain.brief import DEFAULT_BRIEF_TIME, parse_brief_time
from family_bot.domain.schedule import yearly_recurrence
from family_bot.models import ChatMessage, Event, FamilyMember, Memory, Reminder

_TEXT_MAX = 500
_EVENT_TITLE_MAX = Event._meta.get_field("title").max_length


class RememberHandler:
    """Saves a fact, date, rule, preference, or a brief item or time. Rules and the brief change what the bot does,
    so they get a visible reply."""

    capability = "remember facts, birthdays, rules for yourself and what people like"

    def apply(self, action: Remember, context: ActionContext) -> Outcome:
        source = context.source(action.message_id)
        text = required_text(action.text, "text", _TEXT_MAX)
        kind = Memory.Kind(action.kind)
        if (kind == Memory.Kind.DATE) != (action.day is not None):
            raise ActionRejected("a day is needed for the date kind and only for it")
        if kind == Memory.Kind.BRIEF_TIME:
            text = _brief_time(text)
        about = context.member(action.about) if action.about is not None else None
        replaced = self._replaced(action, kind)

        memory = Memory.objects.create(
            kind=kind,
            text=text,
            date=action.day,
            about=about,
            said_by=source.author,
            source_message=source,
            source_text=source.text,
            source_image_text=source.image_text,
        )
        if replaced is not None:
            _archive(replaced, context, replaced_by=memory)
        if kind == Memory.Kind.BRIEF_TIME:
            # The brief has one time: the new one replaces any other, named or not.
            for other in Memory.objects.filter(kind=kind).exclude(pk=memory.pk):
                _archive(other, context, replaced_by=memory)
        if kind == Memory.Kind.DATE:
            self._add_yearly_event(memory, about, source, context)

        facts = _changed(kind, text, replaced)
        if facts is None:
            return Outcome(saved_message_id=action.message_id)
        return Outcome(saved_message_id=action.message_id, reply=Reply(facts), reply_to=action.message_id)

    def _replaced(self, action: Remember, kind: Memory.Kind) -> Memory | None:
        if action.replaces_memory_id is None:
            return None
        replaced = Memory.objects.filter(pk=action.replaces_memory_id, kind=kind).first()
        if replaced is None:
            raise ActionRejected(f"no {kind} memory {action.replaces_memory_id} to replace")
        return replaced

    def _add_yearly_event(
        self, memory: Memory, about: FamilyMember | None, source: ChatMessage, context: ActionContext
    ) -> None:
        """A birthday or anniversary also lands in the morning brief every year."""
        event = Event.objects.create(
            chat_id=context.chat_id,
            title=memory.text[:_EVENT_TITLE_MAX],
            starts_on=memory.date,
            recurrence=yearly_recurrence(memory.date),
            memory=memory,
            created_by=source.author,
            source_message=source,
        )
        if about is not None:
            event.people.add(about)


def _changed(kind: Memory.Kind, text: str, replaced: Memory | None) -> str | None:
    """What to say about a saved memory that changes the bot's behaviour; None for the rest, which get only a ✍."""
    if kind == Memory.Kind.RULE:
        return f"Запомнил правило: {text}" if replaced is None else f"Заменил правило «{replaced.text}» на: {text}"
    if kind == Memory.Kind.BRIEF_TIME:
        return f"Сводка теперь приходит каждый день в {text}"
    if kind == Memory.Kind.BRIEF_ITEM:
        if replaced is None:
            return f"Добавил в утреннюю сводку: {text}"
        return f"Заменил в утренней сводке «{replaced.text}» на: {text}"
    return None


def _archive(memory: Memory, context: ActionContext, replaced_by: Memory | None = None) -> None:
    """Takes a memory out of use. A birthday's yearly plan stops too, as deleting the memory once did."""
    memory.archived_at = context.now
    memory.replaced_by = replaced_by
    memory.save(update_fields=("archived_at", "replaced_by", "updated_at"))
    for event in Event.objects.filter(memory=memory, status=Event.Status.ACTIVE):
        event.status = Event.Status.CANCELLED
        event.save(update_fields=("status", "updated_at"))
        Reminder.objects.cancel_pending_for(event)


# Memories have no chat_id on purpose: the bot serves one family. Events and reminders keep one because they are sent.


class ForgetHandler:
    """Archives a memory: the bot stops using it, the history keeps it. Removing is easy to miss, so it always gets
    a reply saying what was forgotten."""

    capability = "forget something when asked"

    def apply(self, action: Forget, context: ActionContext) -> Outcome:
        context.source(action.message_id)
        memory = Memory.objects.filter(pk=action.memory_id).first()
        if memory is None:
            raise ActionRejected(f"no memory {action.memory_id}")
        _archive(memory, context)
        return Outcome(reply=Reply(_forgotten(memory)), reply_to=action.message_id)


class ListRulesHandler:
    """Lists the rules from the database, so the list is exact and costs no AI tokens to write."""

    capability = "list your rules"

    def apply(self, action: ListRules, context: ActionContext) -> Outcome:
        if context.source(action.message_id).answered_at:
            # The assistant already answered this message; a second reply would repeat it.
            return Outcome()
        rules = Memory.objects.filter(kind=Memory.Kind.RULE).select_related("said_by").order_by("created_at")
        if not rules:
            return Outcome(reply=Reply("Правил пока нет."), reply_to=action.message_id)
        lines = [f"{number}. {rule.text}{_by(rule)}" for number, rule in enumerate(rules, start=1)]
        reply = Reply("Правила:", exact="\n".join(lines))
        return Outcome(reply=reply, reply_to=action.message_id)


def _brief_time(text: str) -> str:
    """Checked here, at the edge, so the sender can always read the time it books by."""
    try:
        return f"{parse_brief_time(text):%H:%M}"
    except ValueError:
        raise ActionRejected(f"the brief time must be HH:MM, not {text!r}") from None


def _forgotten(memory: Memory) -> str:
    if memory.kind == Memory.Kind.RULE:
        return f"Забыл правило: {memory.text}"
    if memory.kind == Memory.Kind.BRIEF_ITEM:
        # Removing the last item turns the brief off; the family must not wait for it the next morning.
        off = " Больше сводок не будет, пока не добавите что-нибудь." if Memory.objects.brief_schedule() is None else ""
        return f"Убрал из утренней сводки: {memory.text.rstrip('.')}.{off}"
    if memory.kind == Memory.Kind.BRIEF_TIME:
        return f"Сводка снова приходит в {DEFAULT_BRIEF_TIME:%H:%M}"
    return f"Забыл запись: {memory.text}"


def _by(rule: Memory) -> str:
    return f" ({rule.said_by.display_name})" if rule.said_by else ""
