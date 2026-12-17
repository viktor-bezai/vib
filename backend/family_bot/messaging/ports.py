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
    # The line shown under it; a round video has none.
    caption: str | None = None


@dataclass(frozen=True)
class PointTarget:
    """An earlier message to point to, and how to name it when there are several ("20.06.2026")."""

    message_id: int
    label: str


@dataclass(frozen=True)
class Pointed:
    """The message that points, and the targets known to be gone or not reachable, which need a copy instead."""

    message_id: int | None
    unreachable: tuple[int, ...]


class DeliveryFailed(Exception):
    """The messenger did not take the message or reaction."""


class Messenger(Protocol):
    """Sends to the family chat. Sync, like the services that call it."""

    def send(self, chat_id: int, text: str, reply_to: int | None = None) -> int:
        """Sends a message and returns its id."""
        ...

    def react(self, chat_id: int, message_id: int, emoji: str) -> None: ...

    def send_media(self, chat_id: int, media: Sequence[OutgoingMedia], reply_to: int | None = None) -> list[int]:
        """Sends kept photos and videos again, as albums where the messenger allows. Returns the new messages' ids."""
        ...

    def point(self, chat_id: int, text: str, targets: Sequence[PointTarget], reply_to: int | None = None) -> Pointed:
        """Sends `text` showing where earlier messages are in the chat, so nothing is sent twice. What it cannot
        point to comes back in `unreachable`; with none reachable, nothing is sent. A deleted message is noticed
        only when it is the one target: a link among several cannot be checked, and then opens nothing."""
        ...


class DownloadFailed(Exception):
    """The messenger did not give the file."""


class FileSource(Protocol):
    """Gets a file someone sent to the chat, by the messenger's own id for it."""

    def download(self, file_id: str) -> bytes: ...
