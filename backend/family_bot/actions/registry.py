from family_bot.actions.base import ActionContext, ActionHandler, Outcome
from family_bot.actions.events import CancelEventHandler, SaveEventHandler
from family_bot.actions.members import AddNicknameHandler, SetNameHandler
from family_bot.actions.memories import ForgetHandler, ListRulesHandler, RememberHandler
from family_bot.actions.reminders import CancelReminderHandler, CreateReminderHandler
from family_bot.domain.actions import (
    Action,
    AddNickname,
    CancelEvent,
    CancelReminder,
    CreateReminder,
    Forget,
    ListRules,
    Remember,
    SaveEvent,
    SetName,
)

# Registry: a new action is one schema in domain/actions.py, one handler and one line here.
HANDLERS: dict[type, ActionHandler] = {
    SaveEvent: SaveEventHandler(),
    CancelEvent: CancelEventHandler(),
    CreateReminder: CreateReminderHandler(),
    CancelReminder: CancelReminderHandler(),
    Remember: RememberHandler(),
    Forget: ForgetHandler(),
    SetName: SetNameHandler(),
    AddNickname: AddNicknameHandler(),
    ListRules: ListRulesHandler(),
}


def capabilities() -> tuple[str, ...]:
    """What the actions let the bot do, each said once."""
    return tuple(dict.fromkeys(handler.capability for handler in HANDLERS.values() if handler.capability))


def apply_action(action: Action, context: ActionContext) -> Outcome:
    """Raises ActionRejected when the action fails its handler's checks."""
    return HANDLERS[type(action)].apply(action, context)
