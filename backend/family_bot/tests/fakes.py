"""Test doubles for the bot's ports. No test calls a real API."""

from datetime import timedelta

from family_bot.ai.ports import (
    OutputT,
    StructuredRequest,
    StructuredResult,
    TokenUsage,
    TranscriptionRequest,
    TranscriptionResult,
)
from family_bot.messaging.ports import DeliveryFailed, DownloadFailed, OutgoingMedia, Pointed, PointTarget
from family_bot.storage.ports import StoreFailed


class FakeTextModel:
    """Returns a fixed answer (or raises `fail_with`) and counts the calls. Answers put in `then` come first, one
    per call, for a task that asks twice."""

    def __init__(self, answer, usage: TokenUsage, model_id: str = "claude-haiku-5-5") -> None:
        self.answer = answer
        self.then: list = []
        self._usage = usage
        self._model_id = model_id
        self.calls = 0
        self.requests: list[StructuredRequest] = []
        self.fail_with: Exception | None = None

    @property
    def model_id(self) -> str:
        return self._model_id

    def generate_structured(self, request: StructuredRequest[OutputT]) -> StructuredResult[OutputT]:
        self.calls += 1
        self.requests.append(request)
        if self.fail_with:
            raise self.fail_with
        answer = self.then.pop(0) if self.then else self.answer
        return StructuredResult(value=answer, usage=self._usage, model_id=self._model_id)


class FakeSpeechModel:
    """Hears a fixed text and bills the recording's own length, as gpt-transcribe does."""

    def __init__(self, text: str, model_id: str = "gpt-transcribe") -> None:
        self.text = text
        self._model_id = model_id
        self.requests: list[TranscriptionRequest] = []

    @property
    def model_id(self) -> str:
        return self._model_id

    def transcribe(self, request: TranscriptionRequest) -> TranscriptionResult:
        self.requests.append(request)
        usage = TokenUsage(0, 0, audio_seconds=request.duration_seconds)
        return TranscriptionResult(text=self.text, usage=usage, model_id=self._model_id)


class FakeMessenger:
    """Records what the bot would show in the chat."""

    def __init__(self) -> None:
        self.sent: list[tuple[int, str, int | None]] = []
        self.reactions: list[tuple[int, int, str]] = []
        self.media: list[tuple[int, list[OutgoingMedia], int | None]] = []
        self.pointed: list[tuple[str, list[int], int | None]] = []
        # Messages deleted from the chat, and whether the chat has message links (a supergroup), as Telegram does.
        self.deleted: set[int] = set()
        self.has_links = True
        self.refuse_sends = 0  # How many sends to refuse first, as Telegram does when it is down.

    def send(self, chat_id: int, text: str, reply_to: int | None = None) -> int:
        if self.refuse_sends:
            self.refuse_sends -= 1
            raise DeliveryFailed("refused")
        self.sent.append((chat_id, text, reply_to))
        return len(self.sent)

    def react(self, chat_id: int, message_id: int, emoji: str) -> None:
        self.reactions.append((chat_id, message_id, emoji))

    def send_media(self, chat_id: int, media: list[OutgoingMedia], reply_to: int | None = None) -> list[int]:
        self.media.append((chat_id, list(media), reply_to))
        return [700 + len(self.media) * 10 + i for i in range(len(media))]

    def point(self, chat_id: int, text: str, targets: list[PointTarget], reply_to: int | None = None) -> Pointed:
        ids = [target.message_id for target in targets]
        if len(ids) > 1 and not self.has_links:
            return Pointed(message_id=None, unreachable=tuple(ids))
        self.pointed.append((text, ids, reply_to))
        gone = tuple(ids) if len(ids) == 1 and ids[0] in self.deleted else ()
        return Pointed(message_id=500 + len(self.pointed), unreachable=gone)


class FakeFiles:
    """FileSource that serves the same bytes for any id but the `missing` ones, and records which ids were
    downloaded."""

    def __init__(self, data: bytes = b"picture") -> None:
        self.data = data
        self.downloaded: list[str] = []
        self.missing: set[str] = set()

    @property
    def downloads(self) -> int:
        return len(self.downloaded)

    def download(self, file_id: str) -> bytes:
        if file_id in self.missing:
            raise DownloadFailed("gone")
        self.downloaded.append(file_id)
        return self.data


class FakeStore:
    """MediaStore in memory. While `down` is set, every call fails, as the bucket does when Spaces is down."""

    def __init__(self) -> None:
        self.files: dict[str, tuple[bytes, str]] = {}
        self.puts = 0
        self.down = False

    def put(self, key: str, data: bytes, media_type: str) -> None:
        if self.down:
            raise StoreFailed("down")
        self.puts += 1
        self.files[key] = (data, media_type)

    def delete(self, key: str) -> None:
        if self.down:
            raise StoreFailed("down")
        self.files.pop(key, None)

    def link(self, key: str, expires_in: timedelta) -> str:
        return f"https://store.test/{key}?expires={int(expires_in.total_seconds())}"
