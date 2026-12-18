"""The Anthropic adapter for TextModel. The only module that imports the `anthropic` SDK."""

import base64
from collections.abc import Sequence

import anthropic
import pydantic
from anthropic.types import (
    CacheControlEphemeralParam,
    ContentBlock,
    ContentBlockParam,
    Message,
    MessageParam,
    ToolUnionParam,
)

from family_bot.ai.ports import (
    AIError,
    Attachment,
    InvalidOutput,
    OutOfFunds,
    OutputT,
    ProviderUnavailable,
    StructuredRequest,
    StructuredResult,
    TokenUsage,
    WebSearch,
)
from family_bot.domain.files import PDF_MEDIA_TYPE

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
# A turn with server tools may pause; each resume is billed, so a stuck turn stops here.
_MAX_RESUMES = 3


class AnthropicTextModel:
    """Adapter: a TextModel on the Claude Messages API, with structured outputs."""

    def __init__(self, client: anthropic.Anthropic, model_id: str, effort: str, cache_ttl: str) -> None:
        self._client = client
        self._model_id = model_id
        self._effort = effort
        self._cache: CacheControlEphemeralParam = {"type": "ephemeral", "ttl": cache_ttl}

    @property
    def model_id(self) -> str:
        return self._model_id

    def generate_structured(self, request: StructuredRequest[OutputT]) -> StructuredResult[OutputT]:
        # messages.create, not messages.parse: parse raises on a bad answer before we can read its usage,
        # and a refused or cut-off answer is billed too.
        schema = anthropic.transform_schema(request.schema.model_json_schema())
        tools = _tools(request.web_search)
        messages: list[MessageParam] = [{"role": "user", "content": self._user_content(request)}]
        usage = TokenUsage(input_tokens=0, output_tokens=0)
        container: str | None = None
        for turn in range(_MAX_RESUMES + 1):
            try:
                response = self._call(request, schema, tools, messages, container)
            except AIError as error:
                if turn == 0:
                    raise
                # The turns before this one were billed; the error carries them to the budget.
                error.usage, error.model_id = usage, self._model_id
                raise
            usage += _usage(response)
            if response.container is not None:
                container = response.container.id
            if response.stop_reason != "pause_turn":
                break
            # The server stopped mid-search; sending its turn back unchanged lets it continue.
            messages.append({"role": "assistant", "content": response.content})

        # Still paused after the last resume lands here too, with every turn's usage.
        if response.stop_reason != "end_turn":
            raise InvalidOutput(f"stop reason {response.stop_reason}", usage=usage, model_id=self._model_id)
        try:
            value = request.schema.model_validate_json(_answer_text(response.content))
        except pydantic.ValidationError as error:
            raise InvalidOutput("the answer does not match the schema", usage=usage, model_id=self._model_id) from error
        return StructuredResult(value=value, usage=usage, model_id=self._model_id)

    def _call(
        self,
        request: StructuredRequest[OutputT],
        schema: dict[str, object],
        tools: list[ToolUnionParam],
        messages: list[MessageParam],
        container: str | None,
    ) -> Message:
        try:
            return self._client.messages.create(
                model=self._model_id,
                max_tokens=request.max_tokens,
                system=[{"type": "text", "text": request.system, "cache_control": self._cache}],
                messages=messages,
                output_config={"effort": self._effort, "format": {"type": "json_schema", "schema": schema}},
                tools=tools or anthropic.omit,
                container=container or anthropic.omit,
            )
        except _OUT_OF_FUNDS as error:
            raise OutOfFunds(str(error)) from error
        except _UNAVAILABLE as error:
            raise ProviderUnavailable(str(error)) from error
        except anthropic.AnthropicError as error:
            raise AIError(str(error)) from error

    def _user_content(self, request: StructuredRequest[OutputT]) -> str | list[ContentBlockParam]:
        if not request.attachments and not request.context:
            return request.user
        # The context goes first with its own cache mark, so a call reads it from the cache with the system prompt.
        context: list[ContentBlockParam] = (
            [{"type": "text", "text": request.context, "cache_control": self._cache}] if request.context else []
        )
        return [
            *context,
            *(_attachment_block(attachment) for attachment in request.attachments),
            {"type": "text", "text": request.user},
        ]


def _attachment_block(attachment: Attachment) -> ContentBlockParam:
    data = base64.standard_b64encode(attachment.data).decode("ascii")
    if attachment.media_type == PDF_MEDIA_TYPE:
        return {"type": "document", "source": {"type": "base64", "media_type": PDF_MEDIA_TYPE, "data": data}}
    return {"type": "image", "source": {"type": "base64", "media_type": attachment.media_type, "data": data}}


def _tools(web_search: WebSearch | None) -> list[ToolUnionParam]:
    if web_search is None:
        return []
    return [
        {
            "type": "web_search_20260318",
            "name": "web_search",
            "max_uses": web_search.max_searches,
            "user_location": {"type": "approximate", "timezone": web_search.timezone},
        }
    ]


def _usage(response: Message) -> TokenUsage:
    server_tools = response.usage.server_tool_use
    return TokenUsage(
        input_tokens=response.usage.input_tokens,
        output_tokens=response.usage.output_tokens,
        cache_read_tokens=response.usage.cache_read_input_tokens or 0,
        cache_write_tokens=response.usage.cache_creation_input_tokens or 0,
        web_searches=server_tools.web_search_requests if server_tools else 0,
    )


def _answer_text(content: Sequence[ContentBlock]) -> str:
    """The JSON answer: the text after the last search or tool block, not any text written before it."""
    tail: list[str] = []
    for block in content:
        if block.type == "text":
            tail.append(block.text)
        elif block.type != "thinking":
            tail = []
    return "".join(tail)
