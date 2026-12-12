from family_bot.actions.base import ActionContext, ActionRejected, Outcome, required_text
from family_bot.domain.actions import CancelEvent, CreateEvent, UpdateEvent
from family_bot.domain.schedule import event_soon_due, is_valid_recurrence, local_moment, occurrences
from family_bot.models import Event, Reminder

_TITLE_MAX = Event._meta.get_field("title").max_length


def _active_event(event_id: int, context: ActionContext) -> Event:
    event = Event.objects.filter(pk=event_id, chat_id=context.chat_id, status=Event.Status.ACTIVE).first()
    if event is None:
        raise ActionRejected(f"no active event {event_id} in this chat")
    return event


def _save(event: Event, action: CreateEvent | UpdateEvent, context: ActionContext) -> Outcome:
    """Checks the details, saves them and books the 1-hour reminder. Shared by create and update."""
    title = required_text(action.title, "title", _TITLE_MAX)
    recurrence = action.recurrence or ""
    if recurrence and not is_valid_recurrence(recurrence):
        raise ActionRejected("the recurrence is not a valid RRULE")
    if next(occurrences(action.day, recurrence, context.today), None) is None:
        raise ActionRejected("the event never happens from today on")
    if action.at and not recurrence and local_moment(action.day, action.at, context.zone) <= context.now:
        raise ActionRejected("the event has already started")
    people = context.members(action.people)

    event.title = title
    event.starts_on = action.day
    event.starts_at = action.at
    event.recurrence = recurrence
    event.save()
    event.people.set(people)
    due = event_soon_due(action.day, action.at, recurrence, context.now, context.zone) if action.at else None
    Reminder.objects.book_event_soon(event, due)
    return Outcome(saved_message_id=action.message_id)


class CreateEventHandler:
    def apply(self, action: CreateEvent, context: ActionContext) -> Outcome:
        source = context.source(action.message_id)
        event = Event(chat_id=context.chat_id, created_by=source.author, source_message=source)
        return _save(event, action, context)


class UpdateEventHandler:
    """Applies "the rehearsal moved to 6" to the same event, so the family never gets two reminders."""

    def apply(self, action: UpdateEvent, context: ActionContext) -> Outcome:
        context.source(action.message_id)
        return _save(_active_event(action.event_id, context), action, context)


class CancelEventHandler:
    def apply(self, action: CancelEvent, context: ActionContext) -> Outcome:
        context.source(action.message_id)
        event = _active_event(action.event_id, context)
        event.status = Event.Status.CANCELLED
        event.save(update_fields=("status", "updated_at"))
        Reminder.objects.cancel_pending_for(event)
        return Outcome(saved_message_id=action.message_id)
