from dataclasses import dataclass
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field

from family_bot.domain.media import MediaKind

PDF_MEDIA_TYPE = "application/pdf"
CALENDAR_MEDIA_TYPE = "text/calendar"
# Telegram photos always arrive as JPEG; other files are read only in these types.
_PICTURE_MEDIA_TYPES = frozenset({"image/jpeg", "image/png", "image/gif", "image/webp"})
READABLE_MEDIA_TYPES = _PICTURE_MEDIA_TYPES | {PDF_MEDIA_TYPE, CALENDAR_MEDIA_TYPE}
# Voice messages are mostly OGG Opus (MP3 or M4A are allowed), round video messages MP4: all are listened to.
VIDEO_NOTE_MEDIA_TYPE = "video/mp4"
# Telegram gives most videos this type, and a video with none is MP4 too.
VIDEO_MEDIA_TYPE = "video/mp4"
RECORDING_MEDIA_TYPES = frozenset({"audio/ogg", "audio/mpeg", "audio/mp4", VIDEO_NOTE_MEDIA_TYPE})


class FileKind(StrEnum):
    """What the bot can read in a file. Each kind has its own limits (services/file_reader.py)."""

    PICTURE = "picture"
    PDF = "pdf"
    VOICE = "voice"
    CALENDAR = "calendar"
    # Seen through its preview frame only: the bot does not watch or hear a video.
    VIDEO = "video"

    @property
    def label(self) -> str:
        return _KIND_LABELS[self]


_KIND_LABELS = {
    FileKind.PICTURE: "Picture",
    FileKind.PDF: "PDF",
    FileKind.VOICE: "Voice message",
    FileKind.CALENDAR: "Calendar invite",
    FileKind.VIDEO: "Video",
}


@dataclass(frozen=True)
class IncomingFile:
    """A file in a message the bot can read: a photo, an image sent as a file, a PDF, a calendar invite, a voice
    or round video message, or a video. A recording has its length, which decides whether it is heard and what it
    costs. A video has its preview frame, a picture, which is what the bot reads of it.
    """

    file_id: str
    media_type: str
    size_bytes: int | None
    duration_seconds: int | None = None
    is_video: bool = False
    # Sent "as a file". Telegram's ids are typed, so a file can only be sent back as a file.
    is_document: bool = False
    preview: "IncomingFile | None" = None
    # The same for every copy of a file, forwarded or sent again; file_id differs each time.
    unique_id: str = ""

    @property
    def kind(self) -> FileKind:
        # A round video message is MP4 like a video, but it is heard, so the video flag decides, not the type.
        if self.is_video:
            return FileKind.VIDEO
        if self.media_type == PDF_MEDIA_TYPE:
            return FileKind.PDF
        if self.media_type == CALENDAR_MEDIA_TYPE:
            return FileKind.CALENDAR
        return FileKind.VOICE if self.media_type in RECORDING_MEDIA_TYPES else FileKind.PICTURE

    @property
    def media_kind(self) -> MediaKind | None:
        """What the family keeps of this file, or None: an invite and a voice message are not kept."""
        if self.kind is FileKind.PDF:
            return MediaKind.PDF
        if self.kind is FileKind.PICTURE:
            return MediaKind.IMAGE_FILE if self.is_document else MediaKind.PHOTO
        # The type is the sender's app's word for it: only a real video type is kept as one.
        if self.kind is FileKind.VIDEO and self.media_type.startswith("video/"):
            return MediaKind.VIDEO
        if self.kind is FileKind.VOICE and self.media_type == VIDEO_NOTE_MEDIA_TYPE:
            return MediaKind.ROUND_VIDEO
        return None


class FileReading(BaseModel):
    """What the model read in a file."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    text: str = Field(
        description="Everything useful in the file as plain text: all its text, dates, times, names, places "
        "and amounts, every row of a table; for a photo without text, what it shows in one or two sentences."
    )
