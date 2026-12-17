"""Where kept photos and videos are copied. No storage SDK is imported here; adapters in storage/ implement it."""

from datetime import timedelta
from typing import Protocol


class StoreFailed(Exception):
    """The store did not take, give or delete the file."""


class MediaStore(Protocol):
    """A private place for the family's photos and videos, by key. Nothing in it is public."""

    def put(self, key: str, data: bytes, media_type: str) -> None: ...

    def delete(self, key: str) -> None:
        """Deleting a key that is not there is not an error."""
        ...

    def link(self, key: str, expires_in: timedelta) -> str:
        """A link that opens the file for a short time, then stops working."""
        ...
