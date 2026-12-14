import logging
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Protocol, TypeVar

from django.utils import timezone

from family_bot.ai.catalog import CATALOG
from family_bot.ai.ports import (
    AIError,
    BudgetExceeded,
    OutputT,
    SpeechModel,
    StructuredRequest,
    StructuredResult,
    Task,
    TextModel,
    TokenUsage,
    TranscriptionRequest,
    TranscriptionResult,
)
from family_bot.models import AIUsage

logger = logging.getLogger(__name__)


class _Billable(Protocol):
    """What the router needs from any call's result to record its cost."""

    @property
    def usage(self) -> TokenUsage: ...

    @property
    def model_id(self) -> str: ...


ResultT = TypeVar("ResultT", bound=_Billable)


class ModelRouter:
    """Strategy: picks the model for each task, keeps each task under its own monthly budget, records every call.

    Services call the router with a Task and never name a model, so a model change is a settings change.
    """

    def __init__(
        self,
        models: Mapping[Task, TextModel],
        budgets: Mapping[Task, Decimal],
        clock: Callable[[], datetime] = timezone.now,
        bill_as: Task | None = None,
        speech_models: Mapping[Task, SpeechModel] | None = None,
    ) -> None:
        self._models = models
        self._speech_models = speech_models or {}
        self._budgets = budgets
        self._clock = clock
        # When set, every call is checked against and recorded under this one ledger (test runs).
        self._bill_as = bill_as

    def generate_structured(self, task: Task, request: StructuredRequest[OutputT]) -> StructuredResult[OutputT]:
        model = self._models[task]
        return self._billed(task, lambda: model.generate_structured(request))

    def transcribe(self, task: Task, request: TranscriptionRequest) -> TranscriptionResult:
        model = self._speech_models[task]
        return self._billed(task, lambda: model.transcribe(request))

    def _billed(self, task: Task, call: Callable[[], ResultT]) -> ResultT:
        """Makes the call only under budget, and records what it cost, a failed call's billed part too."""
        ledger = self._bill_as or task
        self._check_budget(ledger)
        try:
            result = call()
        except AIError as error:
            # A refused or broken answer, or search turns before a failure, are billed too.
            if error.usage is not None:
                self._record(ledger, error.model_id, error.usage)
            raise
        self._record(ledger, result.model_id, result.usage)
        return result

    def _record(self, task: Task, model_id: str, usage: TokenUsage) -> None:
        cost = CATALOG[model_id].cost(usage)
        AIUsage.objects.create(
            task=task.value,
            model_id=model_id,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            cache_read_tokens=usage.cache_read_tokens,
            cache_write_tokens=usage.cache_write_tokens,
            web_searches=usage.web_searches,
            audio_seconds=usage.audio_seconds,
            cost_usd=cost,
        )
        logger.info(
            "AI call task=%s model=%s in=%d out=%d searches=%d audio=%ds cost=%s",
            task.value,
            model_id,
            usage.input_tokens,
            usage.output_tokens,
            usage.web_searches,
            usage.audio_seconds,
            cost,
        )

    def _check_budget(self, task: Task) -> None:
        # Calendar month in UTC, the same month the Console's spend limit uses.
        now = self._clock().astimezone(UTC)
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        next_month = (month_start + timedelta(days=32)).replace(day=1)
        spent = AIUsage.objects.spent_between(month_start, next_month, task=task.value)
        budget = self._budgets[task]
        if spent >= budget:
            raise BudgetExceeded(f"{task.value} spent ${spent} of ${budget} this month")
