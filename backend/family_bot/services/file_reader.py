import logging
from dataclasses import dataclass
from zoneinfo import ZoneInfo

from family_bot.ai.ports import AIError, Attachment, StructuredRequest, Task, TranscriptionRequest
from family_bot.ai.prompts import load_prompt
from family_bot.ai.router import ModelRouter
from family_bot.domain import FileKind, IncomingFile
from family_bot.domain.calendar_invite import calendar_text
from family_bot.domain.files import FileReading
from family_bot.messaging.ports import DownloadFailed, FileSource

logger = logging.getLogger(__name__)

_PROMPT = "read_file_v1"


@dataclass(frozen=True)
class _Limits:
    """How big a file may be, and how much of what was read is kept."""

    max_bytes: int
    max_text_length: int


_LIMITS = {
    # Sent as base64, a bigger picture would pass the API's 5 MB limit for one image.
    FileKind.PICTURE: _Limits(max_bytes=3_750_000, max_text_length=4_000),
    # 20 MB is the most a bot may download from Telegram. The text goes into every AI call for 7 days,
    # so a long PDF keeps its useful parts, not every word (Viktor chose 12,000 characters, 2026-12-14).
    FileKind.PDF: _Limits(max_bytes=20_000_000, max_text_length=12_000),
    # Every word said is kept, so the same room as a PDF: about 15 minutes of speech.
    FileKind.VOICE: _Limits(max_bytes=20_000_000, max_text_length=12_000),
    # Read in code, not by the AI. A school's whole year fits in 1 MB; the kept text is a PDF's.
    FileKind.CALENDAR: _Limits(max_bytes=1_000_000, max_text_length=12_000),
}
# Russian text is close to a token a character, and a cut answer is no answer, so tokens have room.
_MAX_TOKENS = {FileKind.PICTURE: 4_000, FileKind.PDF: 16_000}
_DESCRIPTIONS = {FileKind.PICTURE: "A picture.", FileKind.PDF: "A PDF file."}
# What fits in the kept text (12,000 characters): a longer one would be paid for in full and kept half heard.
_MAX_RECORDING_SECONDS = 15 * 60


class FileReader:
    """Use case: turns a picture, a PDF, a calendar invite, a voice message or a video's preview into text once,
    when it arrives.

    Only the text is kept (ChatMessage.file_text), never the file, so the analyzer, answers and reminders
    read a file like any other message and nothing pays to read it twice.
    """

    def __init__(self, router: ModelRouter, files: FileSource, zone: ZoneInfo) -> None:
        self._router = router
        self._files = files
        # An invite's times are shown in the family's zone, like every other time the AI reads.
        self._zone = zone

    @property
    def capabilities(self) -> tuple[str, ...]:
        return (
            "read pictures people send: photos, screenshots, school schedules, receipts",
            "read PDF files people send: tickets, bills, school letters, schedules",
            "read calendar invites people send (.ics files from a school, a doctor, an airline)",
            "listen to voice messages and round video messages: what is said in them counts like typed text",
            "see what a video shows from its preview frame only, not its sound or the rest of it",
        )

    def read(self, file: IncomingFile, caption: str) -> str:
        """What the file holds, as text; empty when it could not be read (too big, not delivered, AI failed)."""
        if file.kind is FileKind.VIDEO:
            # Its preview is enough to tell what a video shows, at a picture's price.
            return self.read(file.preview, caption) if file.preview is not None else ""
        limits = _LIMITS[file.kind]
        if file.size_bytes is not None and file.size_bytes > limits.max_bytes:
            logger.warning("File not read: %d bytes is too big for a %s", file.size_bytes, file.kind)
            return ""
        if file.kind is FileKind.VOICE and (file.duration_seconds or 0) > _MAX_RECORDING_SECONDS:
            logger.warning("Recording not heard: %d seconds is too long", file.duration_seconds)
            return ""
        try:
            data = self._files.download(file.file_id)
        except DownloadFailed as error:
            logger.warning("File not read, the download failed: %s", error)
            return ""
        if len(data) > limits.max_bytes:
            logger.warning("File not read: %d bytes is too big for a %s", len(data), file.kind)
            return ""
        if file.kind is FileKind.CALENDAR:
            return self._open_calendar(data)[: limits.max_text_length]
        attachment = Attachment(media_type=file.media_type, data=data)
        try:
            text = (
                self._listen(file, attachment) if file.kind is FileKind.VOICE else self._look(file, attachment, caption)
            )
        except AIError as error:
            logger.warning("File not read, the AI call failed: %s", type(error).__name__)
            return ""
        return text.strip()[: limits.max_text_length]

    def _open_calendar(self, data: bytes) -> str:
        try:
            return calendar_text(data, self._zone)
        # The file comes from anyone, and the parser may fail in ways we cannot list: it must never lose the message.
        except Exception as error:
            logger.warning("Calendar invite not read: %s", type(error).__name__)
            return ""

    def _listen(self, file: IncomingFile, recording: Attachment) -> str:
        request = TranscriptionRequest(audio=recording, duration_seconds=file.duration_seconds or 0)
        return self._router.transcribe(Task.TRANSCRIBE, request).text

    def _look(self, file: IncomingFile, document: Attachment, caption: str) -> str:
        about = f"{_DESCRIPTIONS[file.kind]} Write at most {_LIMITS[file.kind].max_text_length} characters."
        request = StructuredRequest(
            system=load_prompt(_PROMPT),
            user=f"{about}\nThe caption: {caption}" if caption else f"{about}\nNo caption.",
            schema=FileReading,
            max_tokens=_MAX_TOKENS[file.kind],
            attachments=(document,),
        )
        return self._router.generate_structured(Task.READ_FILE, request).value.text
