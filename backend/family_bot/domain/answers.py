from pydantic import BaseModel, ConfigDict, Field


class AnswerReply(BaseModel):
    """The model's reply to a message addressed to the bot."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    reply: str | None = Field(
        description="The answer, in Russian. Null for a dry instruction to save or remind (it gets a ✍); "
        "a short reaction when someone tells you something with a hook."
    )
