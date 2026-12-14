from pydantic import BaseModel, ConfigDict, Field


class Announcement(BaseModel):
    """What the model writes to tell the family what the bot learned."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str | None = Field(
        description="The message in Russian, in your voice; null when nothing is really new (only reworded)."
    )
