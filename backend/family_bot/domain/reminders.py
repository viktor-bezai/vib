from pydantic import BaseModel, ConfigDict, Field


class ReminderText(BaseModel):
    """The words of one reminder, as the model writes them."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str = Field(description="The reminder, in Russian, ready to send, with an @username tag for each person.")
