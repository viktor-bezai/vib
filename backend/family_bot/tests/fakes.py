"""Test doubles for the bot's ports. No test calls a real API."""

from family_bot.ai.ports import (
    OutputT,
    StructuredRequest,
    StructuredResult,
    TokenUsage,
    TranscriptionRequest,
    TranscriptionResult,
)
from family_bot.messaging.ports import DeliveryFailed


class FakeTextModel:
    """Returns a fixed answer (or raises `fail_with`) and counts the calls."""

    def __init__(self, answer, usage: TokenUsage, model_id: str = "claude-haiku-5-5") -> None:
        self.answer = answer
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
        return StructuredResult(value=self.answer, usage=self._usage, model_id=self._model_id)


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
        self.refuse_sends = 0  # How many sends to refuse first, as Telegram does when it is down.

    def send(self, chat_id: int, text: str, reply_to: int | None = None) -> int:
        if self.refuse_sends:
            self.refuse_sends -= 1
            raise DeliveryFailed("refused")
        self.sent.append((chat_id, text, reply_to))
        return len(self.sent)

    def react(self, chat_id: int, message_id: int, emoji: str) -> None:
        self.reactions.append((chat_id, message_id, emoji))


class FakeFiles:
    """FileSource that serves the same bytes for any id and counts the downloads."""

    def __init__(self, data: bytes = b"picture") -> None:
        self.data = data
        self.downloads = 0

    def download(self, file_id: str) -> bytes:
        self.downloads += 1
        return self.data
