"""What services may ask of the chat. No messenger SDK is imported here; adapters in messaging/ implement it."""

from typing import Protocol


class DeliveryFailed(Exception):
    """The messenger did not take the message or reaction."""


class Messenger(Protocol):
    """Sends to the family chat. Sync, like the services that call it."""

    def send(self, chat_id: int, text: str, reply_to: int | None = None) -> int:
        """Sends a message and returns its id."""
        ...

    def react(self, chat_id: int, message_id: int, emoji: str) -> None: ...


class DownloadFailed(Exception):
    """The messenger did not give the file."""


class FileSource(Protocol):
    """Gets a file someone sent to the chat, by the messenger's own id for it."""

    def download(self, file_id: str) -> bytes: ...
