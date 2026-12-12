"""Test doubles for the bot's ports. No test calls a real API."""

from family_bot.ai.ports import OutputT, StructuredRequest, StructuredResult, TokenUsage


class FakeTextModel:
    """Returns a fixed answer (or raises `fail_with`) and counts the calls."""

    def __init__(self, answer, usage: TokenUsage, model_id: str = "claude-haiku-5-5") -> None:
        self._answer = answer
        self._usage = usage
        self._model_id = model_id
        self.calls = 0
        self.fail_with: Exception | None = None

    @property
    def model_id(self) -> str:
        return self._model_id

    def generate_structured(self, request: StructuredRequest[OutputT]) -> StructuredResult[OutputT]:
        self.calls += 1
        if self.fail_with:
            raise self.fail_with
        return StructuredResult(value=self._answer, usage=self._usage, model_id=self._model_id)
