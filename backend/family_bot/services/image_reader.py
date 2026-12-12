import logging

from family_bot.ai.ports import AIError, Image, StructuredRequest, Task
from family_bot.ai.prompts import load_prompt
from family_bot.ai.router import ModelRouter
from family_bot.domain import IncomingImage
from family_bot.domain.images import ImageReading
from family_bot.messaging.ports import DownloadFailed, FileSource

logger = logging.getLogger(__name__)

_PROMPT = "read_image_v1"
_MAX_TOKENS = 4000
_MAX_TEXT_LENGTH = 4000
# Sent as base64, a bigger file would pass the API's 5 MB limit for one image.
MAX_IMAGE_BYTES = 3_750_000


class ImageReader:
    """Use case: turns a picture into text once, when it arrives.

    Only the text is kept (ChatMessage.image_text), never the file, so the analyzer, answers and reminders
    read a picture like any other message and nothing pays to look at it twice.
    """

    def __init__(self, router: ModelRouter, files: FileSource) -> None:
        self._router = router
        self._files = files

    @property
    def capabilities(self) -> tuple[str, ...]:
        return ("read pictures people send: photos, screenshots, school schedules, receipts",)

    def read(self, image: IncomingImage, caption: str) -> str:
        """What the picture shows, as text; empty when it could not be read (too big, not delivered, AI failed)."""
        if image.size_bytes is not None and image.size_bytes > MAX_IMAGE_BYTES:
            logger.warning("Picture not read: %d bytes is too big", image.size_bytes)
            return ""
        try:
            data = self._files.download(image.file_id)
        except DownloadFailed as error:
            logger.warning("Picture not read, the download failed: %s", error)
            return ""
        if len(data) > MAX_IMAGE_BYTES:
            logger.warning("Picture not read: %d bytes is too big", len(data))
            return ""
        request = StructuredRequest(
            system=load_prompt(_PROMPT),
            user=f"The caption: {caption}" if caption else "No caption.",
            schema=ImageReading,
            max_tokens=_MAX_TOKENS,
            images=(Image(media_type=image.media_type, data=data),),
        )
        try:
            text = self._router.generate_structured(Task.READ_IMAGE, request).value.text
        except AIError as error:
            logger.warning("Picture not read, the AI call failed: %s", type(error).__name__)
            return ""
        return text.strip()[:_MAX_TEXT_LENGTH]
