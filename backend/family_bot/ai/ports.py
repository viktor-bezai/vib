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
    # Test runs of the tasks above (python manage.py run_evals). Never routed: only a ledger with its own budget.
    EVAL = "eval"


# The tasks that run in the bot and need a route in AI_ROUTES.
ROUTED_TASKS = (Task.ANALYZE_BURST, Task.ANSWER_QUESTION, Task.JOKE, Task.WRITE_REMINDER, Task.CONFIRM)


@dataclass(frozen=True)
class TokenUsage:
    """Tokens one call used, as the provider reports them."""

    input_tokens: int
    output_tokens: int
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0


@dataclass(frozen=True)
class StructuredRequest(Generic[OutputT]):
    """Ask for an answer that must match `schema`."""

    system: str
    user: str
    schema: type[OutputT]
    max_tokens: int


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


class AIError(Exception):
    """Base for every AI failure a service may need to handle."""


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
        super().__init__(message)
        self.usage = usage
        self.model_id = model_id
