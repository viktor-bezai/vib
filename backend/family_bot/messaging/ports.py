"""What services may ask of the chat. No messenger SDK is imported here; adapters in messaging/ implement it."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from family_bot.domain.media import MediaKind


@dataclass(frozen=True)
class OutgoingMedia:
    """A kept photo or video to send again, by the messenger's own id for it."""

    file_id: str
    kind: MediaKind


class DeliveryFailed(Exception):
    """The messenger did not take the message or reaction."""


class Messenger(Protocol):
    """Sends to the family chat. Sync, like the services that call it."""

    def send(self, chat_id: int, text: str, reply_to: int | None = None) -> int:
        """Sends a message and returns its id."""
        ...

    def react(self, chat_id: int, message_id: int, emoji: str) -> None: ...

    def send_media(self, chat_id: int, media: Sequence[OutgoingMedia], reply_to: int | None = None) -> None:
        """Sends kept photos and videos again, as albums where the messenger allows."""
        ...


class DownloadFailed(Exception):
    """The messenger did not give the file."""


class FileSource(Protocol):
    """Gets a file someone sent to the chat, by the messenger's own id for it."""

    def download(self, file_id: str) -> bytes: ...
