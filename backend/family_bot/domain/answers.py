from pydantic import BaseModel, ConfigDict, Field


class AnswerReply(BaseModel):
    """The model's reply to a message addressed to the bot."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    reply: str | None = Field(
        description="The answer, in Russian. Null when the message is not a question (a plan, a fact or a rule "
        "to remember): those are saved separately and get a ✍."
    )
