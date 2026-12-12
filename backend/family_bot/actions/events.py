from datetime import timedelta

from family_bot.actions.base import ActionContext, ActionRejected, Outcome, required_text
from family_bot.domain.actions import CancelEvent, Repeat, SaveEvent
from family_bot.domain.schedule import (
    MAX_EVENT_REMINDERS,
    MAX_REMIND_BEFORE,
    MAX_SAME_DAY_AFTER,
    build_recurrence,
    local_moment,
    occurrences,
)
from family_bot.models import Event, Reminder

_TITLE_MAX = Event._meta.get_field("title").max_length


def _active_event(event_id: int, context: ActionContext) -> Event:
    event = Event.objects.filter(pk=event_id, chat_id=context.chat_id, status=Event.Status.ACTIVE).first()
    if event is None:
        raise ActionRejected(f"no active event {event_id} in this chat")
    return event


def _recurrence(repeat: Repeat | None) -> str:
    if repeat is None:
        return ""
    try:
        return build_recurrence(repeat.every, repeat.interval, repeat.weekdays or [], repeat.until)
    except ValueError as error:
        raise ActionRejected(str(error)) from error


def _remind_before(minutes: list[int], has_time: bool) -> list[int]:
    offsets = sorted(set(minutes))
    if len(offsets) > MAX_EVENT_REMINDERS:
        raise ActionRejected(f"at most {MAX_EVENT_REMINDERS} reminders for one event")
    latest = 0 if has_time else -MAX_SAME_DAY_AFTER / timedelta(minutes=1)
    if any(not latest <= offset <= MAX_REMIND_BEFORE / timedelta(minutes=1) for offset in offsets):
        same_day = "" if has_time else ", or on the day itself up to 23:59"
        raise ActionRejected(f"a reminder must be 0 minutes to {MAX_REMIND_BEFORE.days} days before{same_day}")
    return offsets


def _save(event: Event, action: SaveEvent, context: ActionContext) -> Outcome:
    """Checks the details, saves them and books the event's reminders."""
    title = required_text(action.title, "title", _TITLE_MAX)
    recurrence = _recurrence(action.repeat)
    if next(occurrences(action.day, recurrence, context.today), None) is None:
        raise ActionRejected("the event never happens from today on")
    if action.at and not recurrence and local_moment(action.day, action.at, context.zone) <= context.now:
        raise ActionRejected("the event has already started")
    people = context.members(action.people)
    remind_before = _remind_before(action.remind_before, has_time=action.at is not None)

    event.title = title
    event.starts_on = action.day
    event.starts_at = action.at
    event.recurrence = recurrence
    event.remind_before = remind_before
    event.save()
    event.people.set(people)
    Reminder.objects.book_for_event(event, context.now, context.zone)
    return Outcome(saved_message_id=action.message_id)


class SaveEventHandler:
    """Creates a plan, or changes the same event ("moved to 6"), so the family never gets two reminders."""

    capability = "remember plans from the chat (day, time, who goes, repeats) and update them when they move"

    def apply(self, action: SaveEvent, context: ActionContext) -> Outcome:
        source = context.source(action.message_id)
        if action.event_id is None:
            event = Event(chat_id=context.chat_id, created_by=source.author, source_message=source)
        else:
            event = _active_event(action.event_id, context)
        return _save(event, action, context)


class CancelEventHandler:
    capability = "mark a plan cancelled"

    def apply(self, action: CancelEvent, context: ActionContext) -> Outcome:
        context.source(action.message_id)
        event = _active_event(action.event_id, context)
        event.status = Event.Status.CANCELLED
        event.save(update_fields=("status", "updated_at"))
        Reminder.objects.cancel_pending_for(event)
        return Outcome(saved_message_id=action.message_id)
