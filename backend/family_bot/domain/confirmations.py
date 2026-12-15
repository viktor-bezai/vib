import re

from pydantic import BaseModel, ConfigDict, Field

_TIME = re.compile(r"\b\d{1,2}:\d{2}\b")


class ConfirmationText(BaseModel):
    """The line the model writes to say what the bot saved."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str | None = Field(
        description="One short line in Russian that says the facts in your voice. "
        "Null only when your answer that was already sent says every fact."
    )


def keeps_facts(facts: str, keep: tuple[str, ...], text: str) -> bool:
    """Every time in the facts and every word to keep is in the text: a wrong day or time is worse than none."""
    return all(word.casefold() in text.casefold() for word in (*_TIME.findall(facts), *keep))
