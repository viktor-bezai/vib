from pydantic import BaseModel, ConfigDict, Field


class ImageReading(BaseModel):
    """What the model read in a picture."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str = Field(
        description="Everything useful in the picture as plain text: all its text, dates, times, names, places "
        "and amounts, every row of a table; for a photo without text, what it shows in one or two sentences."
    )
