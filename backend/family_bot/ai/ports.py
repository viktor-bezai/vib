"""What services may ask of an AI model. No SDK is imported here; adapters in ai/providers/ implement it."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Generic, Protocol, TypeVar

from pydantic import BaseModel

OutputT = TypeVar("OutputT", bound=BaseModel)


class Task(StrEnum):
    """A job the bot needs done. Services name the task; the router picks the model."""

    ANALYZE_BURST = "analyze_burst"
    ANSWER_QUESTION = "answer_question"
    JOKE = "joke"
    WRITE_REMINDER = "write_reminder"
    CONFIRM = "confirm"
    READ_FILE = "read_file"
    WRITE_BRIEF = "write_brief"
    TRANSCRIBE = "transcribe"
    ANNOUNCE = "announce"
    # Test runs of the tasks above (python manage.py run_evals). Never routed: only a ledger with its own budget.
    EVAL = "eval"


# The tasks that run in the bot and need a route in AI_ROUTES.
ROUTED_TASKS = (
    Task.ANALYZE_BURST,
    Task.ANSWER_QUESTION,
    Task.JOKE,
    Task.WRITE_REMINDER,
    Task.CONFIRM,
    Task.READ_FILE,
    Task.WRITE_BRIEF,
    Task.TRANSCRIBE,
    Task.ANNOUNCE,
)
# The routed tasks a speech model serves; every other one needs a text model.
SPEECH_TASKS = frozenset({Task.TRANSCRIBE})


@dataclass(frozen=True)
class TokenUsage:
    """Tokens one call used, as the provider reports them."""

    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    # Searches are billed per search, on top of the tokens their results add.
    web_searches: int = 0
    # Speech is billed by the length of the audio, not by tokens.
    audio_seconds: int = 0

    def __add__(self, other: "TokenUsage") -> "TokenUsage":
        return TokenUsage(
            input_tokens=self.input_tokens + other.input_tokens,
            output_tokens=self.output_tokens + other.output_tokens,
            cache_read_tokens=self.cache_read_tokens + other.cache_read_tokens,
            cache_write_tokens=self.cache_write_tokens + other.cache_write_tokens,
            web_searches=self.web_searches + other.web_searches,
            audio_seconds=self.audio_seconds + other.audio_seconds,
        )


@dataclass(frozen=True)
class WebSearch:
    """Let the model search the web while it answers, at most `max_searches` times.

    `timezone` (an IANA name) tells the search where the family is, so "tomorrow" and local results fit.
    """

    max_searches: int
    timezone: str


@dataclass(frozen=True)
class Attachment:
    """A file for the model to read, as raw bytes: a picture, a PDF or audio, told apart by `media_type`."""

    media_type: str
    data: bytes


@dataclass(frozen=True)
class StructuredRequest(Generic[OutputT]):
    """Ask for an answer that must match `schema`."""

    system: str
    user: str
    schema: type[OutputT]
    max_tokens: int
    web_search: WebSearch | None = None
    # Shown to the model before the user text.
    attachments: tuple[Attachment, ...] = ()
    # What rarely changes between calls (the family, memories), sent before `user` and cached with the system
    # prompt. Anything that changes every call, like the time, belongs in `user`, or the cache never hits.
    context: str = ""


@dataclass(frozen=True)
class StructuredResult(Generic[OutputT]):
    """A parsed answer and what it cost in tokens."""

    value: OutputT
    usage: TokenUsage
    model_id: str


class TextModel(Protocol):
    """A text model that can answer with structured output."""

    @property
    def model_id(self) -> str: ...

    def generate_structured(self, request: StructuredRequest[OutputT]) -> StructuredResult[OutputT]: ...


@dataclass(frozen=True)
class TranscriptionRequest:
    """Write down what is said in a recording. `duration_seconds` is the messenger's, billed if the model gives none."""

    audio: Attachment
    duration_seconds: int


@dataclass(frozen=True)
class TranscriptionResult:
    """What was said, and what it cost."""

    text: str
    usage: TokenUsage
    model_id: str


class SpeechModel(Protocol):
    """A model that turns speech into text."""

    @property
    def model_id(self) -> str: ...

    def transcribe(self, request: TranscriptionRequest) -> TranscriptionResult: ...


class AIError(Exception):
    """Base for every AI failure a service may need to handle.

    `usage` is set when billed work came before the failure (a broken answer, a search turn before an error),
    so the budget still counts it.
    """

    def __init__(self, message: str, usage: TokenUsage | None = None, model_id: str = "") -> None:
        super().__init__(message)
        self.usage = usage
        self.model_id = model_id


class BudgetExceeded(AIError):
    """Our own monthly limit is reached; no call was made."""


class OutOfFunds(AIError):
    """The provider refuses because of credit or a spend limit on its side."""


class ProviderUnavailable(AIError):
    """A temporary problem (rate limit, overload, network). Trying later may work."""


class InvalidOutput(AIError):
    """The model refused, was cut off, or returned something that does not match the schema.

    The call was still billed, so it carries the usage for the budget.
    """

    def __init__(self, message: str, usage: TokenUsage, model_id: str) -> None:
        super().__init__(message, usage=usage, model_id=model_id)
