import mimetypes
from datetime import datetime
from enum import StrEnum
from zoneinfo import ZoneInfo


class MediaKind(StrEnum):
    """A photo or video the family keeps for good (docs/PLAN.md 1.6)."""

    PHOTO = "photo"
    # An image sent "as a file": the full original. Telegram sends it back only as a file, never as a photo.
    IMAGE_FILE = "image_file"
    VIDEO = "video"
    ROUND_VIDEO = "round_video"

    @property
    def label(self) -> str:
        return _LABELS[self]


_LABELS = {
    MediaKind.PHOTO: "Photo",
    MediaKind.IMAGE_FILE: "Image file",
    MediaKind.VIDEO: "Video",
    MediaKind.ROUND_VIDEO: "Round video",
}


def storage_key(message_id: int, sent_at: datetime, media_type: str, zone: ZoneInfo) -> str:
    """Where a kept file's copy lives in the bucket: year and month folders, and a name that starts with the family's
    local time, so files sort by time and a downloaded one still says when it was sent. The message id makes it
    unique: one message holds one file."""
    local = sent_at.astimezone(zone)
    extension = mimetypes.guess_extension(media_type) or ""
    return f"{local:%Y/%m/%Y-%m-%d_%H-%M}_{message_id}{extension}"
