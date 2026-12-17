"""When the bot may joke. The model decides whether a moment deserves a joke; these rules decide whether one is allowed."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass, fields
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from pydantic import BaseModel, ConfigDict, Field


@dataclass(frozen=True)
class JokePolicy:
    """Hard limits, so the bot stays rare even when the chat is full of good moments."""

    max_per_day: int
    min_gap_hours: int
    min_messages: int  # A real conversation, not a lone "ок": at least this many messages in the burst,
    min_authors: int  # from at least this many people.

    @classmethod
    def never(cls) -> "JokePolicy":
        return cls(max_per_day=0, min_gap_hours=0, min_messages=0, min_authors=0)

    def is_sane(self) -> bool:
        values = [getattr(self, field.name) for field in fields(self)]
        return all(type(value) is int and value >= 0 for value in values)

    def allows(
        self, burst_authors: Sequence[int], earlier_jokes: Iterable[datetime], now: datetime, zone: ZoneInfo
    ) -> bool:
        """Whether this burst may get a joke. Checked before the AI call, so a "no" costs nothing."""
        if len(burst_authors) < self.min_messages or len(set(burst_authors)) < self.min_authors:
            return False
        today = now.astimezone(zone).date()
        jokes_today = 0
        for sent_at in earlier_jokes:
            if now - sent_at < timedelta(hours=self.min_gap_hours):
                return False
            jokes_today += sent_at.astimezone(zone).date() == today
        return jokes_today < self.max_per_day


class JokeAnswer(BaseModel):
    """The model's answer. No joke is the usual answer."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    joke: str | None = Field(description="The joke, in Russian, or null when the moment does not deserve one.")
    reply_to: int | None = Field(description="Id of the new message the joke answers, or null with no joke.")
    photo: int | None = Field(
        default=None,
        description='Id of one photo from "Kept photos that may fit" to send with the joke as its caption, or null. '
        "Null for most jokes.",
    )
