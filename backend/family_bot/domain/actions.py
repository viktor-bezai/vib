"""What the analyzer's AI may ask for. Its answer is parsed into these; handlers check each action again."""

from abc import abstractmethod
from datetime import date, time
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, WithJsonSchema

# Structured outputs keep only a few string formats, and "time" there means "17:00:00Z". We want a local "17:00".
LocalTime = Annotated[time, WithJsonSchema({"type": "string", "description": "24-hour HH:MM, family local time."})]


_SUMMARY_TEXT_LENGTH = 60


def _shortened(text: str) -> str:
    return text if len(text) <= _SUMMARY_TEXT_LENGTH else text[: _SUMMARY_TEXT_LENGTH - 1].rstrip() + "…"


class _Action(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    # Each action narrows this to its own literal. Declared here so it comes first in every schema: the model
    # should say which action it means before it writes the action's fields.
    type: str
    message_id: int = Field(description="The id of the new message this action comes from.")

    # Pydantic models are ABCs, so an action type without it cannot be built.
    @abstractmethod
    def summary(self) -> str:
        """What it was about, in Russian, for telling the family it could not be done."""


class Repeat(BaseModel):
    """How a plan repeats. Code builds the RRULE from this, so no rule can be one that never happens."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    every: Literal["day", "week", "month", "year"]
    interval: int = Field(description="1 for every week, 2 for every other week, and so on.")
    # Plain strings, checked in code. The API compiles the schema into a grammar with a size limit; keep it small.
    weekdays: list[str] | None = Field(description="Only for weekly plans on set days: MO TU WE TH FR SA SU.")
    until: date | None = Field(description="The last day it can happen, or null when it has no end.")


class SaveEvent(_Action):
    """A clear plan with a day, new or changed. Carries the whole event as it is now, not only the changed part."""

    type: Literal["save_event"]
    event_id: int | None = Field(description="Id of the upcoming event this changes, or null for a new plan.")
    title: str = Field(description="Short, in Russian, for example 'Репетиция у Саши'.")
    day: date = Field(description="The first day it happens.")
    at: LocalTime | None = Field(description="Start time, or null when only the day is known.")
    repeat: Repeat | None = Field(description="How it repeats, or null for a one-time event.")
    people: list[int] = Field(description="Ids of the family members it is for.")
    remind_before: list[int] = Field(
        description="When to remind, in minutes before the start (before 00:00 of the day when there is no time; "
        "then a negative number is that many minutes after 00:00 on the day itself, -480 for 08:00). "
        "Follow the family's rules and preferences; with none, [60] for a plan with a time and [] without."
    )

    def summary(self) -> str:
        return f"план «{self.title}» на {self.day:%d.%m}"


class CancelEvent(_Action):
    """An upcoming event is off."""

    type: Literal["cancel_event"]
    event_id: int

    def summary(self) -> str:
        return "отмена плана"


class CreateReminder(_Action):
    """Only when someone asks to be reminded at a set time ("напомни в 15:00 позвонить бабушке")."""

    type: Literal["create_reminder"]
    text: str = Field(description="What to say, in Russian.")
    people: list[int] = Field(description="Ids of the family members it is for; the author for 'напомни мне'.")
    day: date
    at: LocalTime

    def summary(self) -> str:
        return f"напоминание «{self.text}» на {self.day:%d.%m} в {self.at:%H:%M}"


class CancelReminder(_Action):
    """A pending reminder is not needed any more."""

    type: Literal["cancel_reminder"]
    reminder_id: int

    def summary(self) -> str:
        return "отмена напоминания"


class Remember(_Action):
    """A fact, date, rule or preference worth keeping after the chat is gone, or an item of the morning brief."""

    type: Literal["remember"]
    # The brief is kinds here, not its own actions: a 10th action makes the schema too large for the API.
    kind: Literal["fact", "date", "rule", "preference", "brief_item", "brief_time"]
    text: str = Field(description="One short sentence, in Russian.")
    topic: str = Field(description="What it is about: one of the topics listed, or a new short one when none fits.")
    about: int | None = Field(description="Id of the family member it is about, or null for the whole family.")
    day: date | None = Field(description="Only for the date kind: the date itself. Null otherwise.")
    replaces_memory_id: int | None = Field(description="Id of an older memory of the same kind this one replaces.")

    def summary(self) -> str:
        # Repeated in the group, so a long memory is cut to its start.
        return f"«{_shortened(self.text)}»"


class Forget(_Action):
    """Someone asks to forget something the bot remembers."""

    type: Literal["forget"]
    memory_id: int

    def summary(self) -> str:
        return "просьба забыть"


class SetName(_Action):
    """The author asks to be called another name ("зови меня Саша"). It always renames the author."""

    type: Literal["set_name"]
    name: str

    def summary(self) -> str:
        return f"новое имя «{self.name}»"


class AddNickname(_Action):
    """Another name the family uses for a member."""

    type: Literal["add_nickname"]
    member_id: int
    nickname: str

    def summary(self) -> str:
        return f"прозвище «{self.nickname}»"


class ListRules(_Action):
    """Someone asks which rules the bot has."""

    type: Literal["list_rules"]

    def summary(self) -> str:
        return "список правил"


Action = Annotated[
    SaveEvent | CancelEvent | CreateReminder | CancelReminder | Remember | Forget | SetName | AddNickname | ListRules,
    Field(discriminator="type"),
]


class BurstAnalysis(BaseModel):
    """The AI's answer for one burst. Most bursts need no action, so an empty list is the usual answer."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    actions: list[Action]
