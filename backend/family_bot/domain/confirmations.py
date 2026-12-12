import re

from pydantic import BaseModel, ConfigDict, Field

_TIME = re.compile(r"\b\d{1,2}:\d{2}\b")


class ConfirmationText(BaseModel):
    """The line the model writes to say what the bot saved."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str = Field(description="One short line in Russian that says the facts in your voice.")


def keeps_times(facts: str, text: str) -> bool:
    """Every time in the facts is in the text: a confirmation that shows another time is worse than none."""
    return all(time in text for time in _TIME.findall(facts))
