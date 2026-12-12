from family_bot.actions.base import ActionContext, ActionHandler, Outcome
from family_bot.actions.events import CancelEventHandler, CreateEventHandler, UpdateEventHandler
from family_bot.actions.members import AddNicknameHandler, SetNameHandler
from family_bot.actions.memories import ForgetHandler, ListRulesHandler, RememberHandler
from family_bot.actions.reminders import CancelReminderHandler, CreateReminderHandler
from family_bot.domain.actions import (
    Action,
    AddNickname,
    CancelEvent,
    CancelReminder,
    CreateEvent,
    CreateReminder,
    Forget,
    ListRules,
    Remember,
    SetName,
    UpdateEvent,
)

# Registry: a new action is one schema in domain/actions.py, one handler and one line here.
HANDLERS: dict[type, ActionHandler] = {
    CreateEvent: CreateEventHandler(),
    UpdateEvent: UpdateEventHandler(),
    CancelEvent: CancelEventHandler(),
    CreateReminder: CreateReminderHandler(),
    CancelReminder: CancelReminderHandler(),
    Remember: RememberHandler(),
    Forget: ForgetHandler(),
    SetName: SetNameHandler(),
    AddNickname: AddNicknameHandler(),
    ListRules: ListRulesHandler(),
}


def apply_action(action: Action, context: ActionContext) -> Outcome:
    """Raises ActionRejected when the action fails its handler's checks."""
    return HANDLERS[type(action)].apply(action, context)
