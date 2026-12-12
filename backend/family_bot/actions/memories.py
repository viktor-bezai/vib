from family_bot.actions.base import ActionContext, ActionRejected, Outcome, Reply, required_text
from family_bot.domain.actions import Forget, ListRules, Remember
from family_bot.domain.schedule import yearly_recurrence
from family_bot.models import ChatMessage, Event, FamilyMember, Memory

_TEXT_MAX = 500
_EVENT_TITLE_MAX = Event._meta.get_field("title").max_length


class RememberHandler:
    """Saves a fact, date, rule or preference. Rules change how the bot behaves, so they get a visible reply."""

    capability = "remember facts, birthdays, rules for yourself and what people like"

    def apply(self, action: Remember, context: ActionContext) -> Outcome:
        source = context.source(action.message_id)
        text = required_text(action.text, "text", _TEXT_MAX)
        kind = Memory.Kind(action.kind)
        if (kind == Memory.Kind.DATE) != (action.day is not None):
            raise ActionRejected("a day is needed for the date kind and only for it")
        about = context.member(action.about) if action.about is not None else None
        replaced = self._replaced(action, kind)

        memory = Memory.objects.create(
            kind=kind, text=text, date=action.day, about=about, said_by=source.author, source_message=source
        )
        if replaced is not None:
            replaced.delete()
        if kind == Memory.Kind.DATE:
            self._add_yearly_event(memory, about, source, context)

        if kind != Memory.Kind.RULE:
            return Outcome(saved_message_id=action.message_id)
        if replaced is None:
            facts = f"Запомнил правило: {text}"
        else:
            facts = f"Заменил правило «{replaced.text}» на: {text}"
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
        """A birthday or anniversary also lands in the morning digest every year."""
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


# Memories have no chat_id on purpose: the bot serves one family. Events and reminders keep one because they are sent.


class ForgetHandler:
    """Removes a memory. Removing is easy to miss, so it always gets a reply saying what was forgotten."""

    capability = "forget something when asked"

    def apply(self, action: Forget, context: ActionContext) -> Outcome:
        context.source(action.message_id)
        memory = Memory.objects.filter(pk=action.memory_id).first()
        if memory is None:
            raise ActionRejected(f"no memory {action.memory_id}")
        memory.delete()
        what = "правило" if memory.kind == Memory.Kind.RULE else "запись"
        return Outcome(reply=Reply(f"Забыл {what}: {memory.text}"), reply_to=action.message_id)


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


def _by(rule: Memory) -> str:
    return f" ({rule.said_by.display_name})" if rule.said_by else ""
