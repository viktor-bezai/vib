"""The Anthropic adapter for TextModel. The only module that imports the `anthropic` SDK."""

import anthropic
import pydantic

from family_bot.ai.ports import (
    AIError,
    InvalidOutput,
    OutOfFunds,
    OutputT,
    ProviderUnavailable,
    StructuredRequest,
    StructuredResult,
    TokenUsage,
)

# Spend-limit errors subclass RateLimitError, so they are matched first: they mean "stop", not "retry".
_OUT_OF_FUNDS = (
    anthropic.PaymentRequiredError,
    anthropic.ContractSpendLimitReachedError,
    anthropic.EnforcedSpendLimitReachedError,
)
_UNAVAILABLE = (
    anthropic.RateLimitError,
    anthropic.APIConnectionError,
    anthropic.InternalServerError,
    anthropic.OverloadedError,
    anthropic.ServiceUnavailableError,
)


class AnthropicTextModel:
    """Adapter: a TextModel on the Claude Messages API, with structured outputs."""

    def __init__(self, client: anthropic.Anthropic, model_id: str, effort: str) -> None:
        self._client = client
        self._model_id = model_id
        self._effort = effort

    @property
    def model_id(self) -> str:
        return self._model_id

    def generate_structured(self, request: StructuredRequest[OutputT]) -> StructuredResult[OutputT]:
        # messages.create, not messages.parse: parse raises on a bad answer before we can read its usage,
        # and a refused or cut-off answer is billed too.
        schema = anthropic.transform_schema(request.schema.model_json_schema())
        try:
            response = self._client.messages.create(
                model=self._model_id,
                max_tokens=request.max_tokens,
                system=[{"type": "text", "text": request.system, "cache_control": {"type": "ephemeral"}}],
                messages=[{"role": "user", "content": request.user}],
                output_config={"effort": self._effort, "format": {"type": "json_schema", "schema": schema}},
            )
        except _OUT_OF_FUNDS as error:
            raise OutOfFunds(str(error)) from error
        except _UNAVAILABLE as error:
            raise ProviderUnavailable(str(error)) from error
        except anthropic.AnthropicError as error:
            raise AIError(str(error)) from error

        usage = TokenUsage(
            input_tokens=response.usage.input_tokens,
            output_tokens=response.usage.output_tokens,
            cache_read_tokens=response.usage.cache_read_input_tokens or 0,
            cache_write_tokens=response.usage.cache_creation_input_tokens or 0,
        )
        text = "".join(block.text for block in response.content if block.type == "text")
        if response.stop_reason != "end_turn":
            raise InvalidOutput(f"stop reason {response.stop_reason}", usage=usage, model_id=self._model_id)
        try:
            value = request.schema.model_validate_json(text)
        except pydantic.ValidationError as error:
            raise InvalidOutput("the answer does not match the schema", usage=usage, model_id=self._model_id) from error
        return StructuredResult(value=value, usage=usage, model_id=self._model_id)
