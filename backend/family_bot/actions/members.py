from family_bot.actions.base import ActionContext, ActionRejected, Outcome, required_text
from family_bot.domain.actions import AddNickname, SetName
from family_bot.models import FamilyMember

_NAME_MAX = FamilyMember._meta.get_field("display_name").max_length


class SetNameHandler:
    """Renames the author only. The action names no other person, so nobody can rename someone else."""

    capability = "call people by the name they ask for"

    def apply(self, action: SetName, context: ActionContext) -> Outcome:
        author = context.source(action.message_id).author
        if author is None:
            raise ActionRejected("the author is not a family member")
        author.display_name = required_text(action.name, "name", _NAME_MAX)
        author.save(update_fields=("display_name", "updated_at"))
        return Outcome(saved_message_id=action.message_id)


class AddNicknameHandler:
    capability = "learn the nicknames the family uses"

    def apply(self, action: AddNickname, context: ActionContext) -> Outcome:
        context.source(action.message_id)
        member = context.member(action.member_id)
        nickname = required_text(action.nickname, "nickname", _NAME_MAX)
        if nickname.casefold() not in {known.casefold() for known in member.nicknames}:
            member.nicknames = [*member.nicknames, nickname]
            member.save(update_fields=("nicknames", "updated_at"))
        return Outcome(saved_message_id=action.message_id)
