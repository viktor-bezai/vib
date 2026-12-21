from datetime import date
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

# The most one answer sends: one Telegram album.
MAX_MEDIA_SENT = 10
# The input section with what a search found; the schema and the prompt name it.
FOUND_SECTION = "Kept files found"


class MediaSearch(BaseModel):
    """What to look for among the family's kept photos, videos and PDFs."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    words: list[str] = Field(
        description="Words to find it by, in Russian, as a caption, a note or a description would say them: "
        'people, places, events, things ("выпускной", "Лиза", "море", "страховка"). A name a document may write in Latin '
        'letters goes in both spellings ("Ауди", "Audi"). Empty to find by date only.'
    )
    sent_from: date | None = Field(
        description='The first day to look in, when they name a time ("летом", "в мае", a birthday or a trip '
        "from memory). Null for any time."
    )
    sent_to: date | None = Field(description="The last day to look in, the same way. Null for any time.")


class MediaDelivery(StrEnum):
    """How found files reach the chat (Viktor, 2026-12-17: point by default, copies only when asked)."""

    POINT = "point"
    SEND = "send"


class AnswerReply(BaseModel):
    """The model's reply to a message addressed to the bot."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    reply: str | None = Field(
        description="The answer, in Russian. Null for a dry instruction to save or remind (it gets a ✍); "
        "a short reaction when someone tells you something with a hook."
    )
    media_search: MediaSearch | None = Field(
        default=None,
        description=f'Only when they ask to see kept photos, videos or PDFs and the input has no "{FOUND_SECTION}" '
        "yet: what to look for. Your reply is then not sent; you answer again with what was found.",
    )
    send_media: list[int] = Field(
        default_factory=list,
        description=f'Ids from "{FOUND_SECTION}" to send with your reply, best first, at most '
        f"{MAX_MEDIA_SENT}. Empty otherwise.",
    )
    media_delivery: MediaDelivery = Field(
        default=MediaDelivery.POINT,
        description='"point" (almost always, also for "покажи", "скинь", "пришли"): show where they are in the chat; '
        'your reply goes on the file or above links to them. "send": only when they ask outright for a copy or '
        'the file from storage ("пришли копию", "достань из хранилища", "перешли сам файл").',
    )
    erase_media: bool = Field(
        default=False,
        description="True only when the message replies to a kept file and plainly asks to delete it "
        "for good, and the input says the asker may. Never on a joke or a hint.",
    )
    media_note: str | None = Field(
        default=None,
        description="When the message replies to a kept file and tells what to remember about it "
        "(who is in it, where, what event, what the document is): that note, short, in Russian. Null otherwise.",
    )
