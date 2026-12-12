from family_bot.actions.base import ActionContext, ActionRejected, Outcome, required_text
from family_bot.domain.actions import CancelReminder, CreateReminder
from family_bot.domain.schedule import local_moment
from family_bot.models import Reminder

_TEXT_MAX = 500


class CreateReminderHandler:
    # Saving alone reminds nobody: the sender that delivers reminders brings that capability.
    capability = None

    def apply(self, action: CreateReminder, context: ActionContext) -> Outcome:
        context.source(action.message_id)
        text = required_text(action.text, "text", _TEXT_MAX)
        due_at = local_moment(action.day, action.at, context.zone)
        if due_at <= context.now:
            raise ActionRejected("the reminder time has passed")
        people = context.members(action.people)
        reminder = Reminder.objects.create(kind=Reminder.Kind.CUSTOM, chat_id=context.chat_id, text=text, due_at=due_at)
        reminder.people.set(people)
        return Outcome(saved_message_id=action.message_id)


class CancelReminderHandler:
    capability = None

    def apply(self, action: CancelReminder, context: ActionContext) -> Outcome:
        context.source(action.message_id)
        cancelled = Reminder.objects.filter(
            pk=action.reminder_id,
            chat_id=context.chat_id,
            kind=Reminder.Kind.CUSTOM,
            status=Reminder.Status.PENDING,
        ).update(status=Reminder.Status.CANCELLED)
        if not cancelled:
            raise ActionRejected(f"no pending custom reminder {action.reminder_id} in this chat")
        return Outcome(saved_message_id=action.message_id)
