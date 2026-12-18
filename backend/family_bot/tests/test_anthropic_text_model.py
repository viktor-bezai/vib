import json

from django.test import SimpleTestCase

import anthropic
import httpx2
from pydantic import BaseModel

from family_bot.ai.ports import (
    Attachment,
    InvalidOutput,
    OutOfFunds,
    ProviderUnavailable,
    StructuredRequest,
    TokenUsage,
    WebSearch,
)
from family_bot.ai.providers import AnthropicTextModel


class Answer(BaseModel):
    text: str


REQUEST = StructuredRequest(system="s", user="u", schema=Answer, max_tokens=100)


def _message(text: str, stop_reason: str = "end_turn") -> dict:
    return {
        "id": "msg_1",
        "type": "message",
        "role": "assistant",
        "model": "claude-haiku-5-5",
        "content": [{"type": "text", "text": text}],
        "stop_reason": stop_reason,
        "stop_sequence": None,
        "usage": {"input_tokens": 120, "output_tokens": 30, "cache_read_input_tokens": 100},
    }


def _model(status: int, body: dict) -> AnthropicTextModel:
    """The adapter on a real SDK client whose HTTP layer returns a fixed response."""
    transport = httpx2.MockTransport(lambda request: httpx2.Response(status, json=body))
    client = anthropic.Anthropic(
        api_key="test", max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=transport)
    )
    return AnthropicTextModel(client=client, model_id="claude-haiku-5-5", effort="low", cache_ttl="5m")


def _search_turn(content: list[dict], stop_reason: str) -> dict:
    return {
        **_message("", stop_reason),
        "content": content,
        "container": {"id": "container_1", "expires_at": "2026-12-12T20:00:00Z"},
        "usage": {"input_tokens": 1000, "output_tokens": 50, "server_tool_use": {"web_search_requests": 1}},
    }


SEARCH = {"type": "server_tool_use", "id": "srvtoolu_1", "name": "web_search", "input": {"query": "погода"}}
SEARCH_REQUEST = StructuredRequest(
    system="s", user="u", schema=Answer, max_tokens=100, web_search=WebSearch(3, "America/Toronto")
)


def _replaying(responses: list[tuple[int, dict]], sent: list[dict], cache_ttl: str = "5m") -> AnthropicTextModel:
    """The adapter on a client that answers each request with the next response and keeps what was sent."""
    replies = iter(responses)

    def respond(request: httpx2.Request) -> httpx2.Response:
        sent.append(json.loads(request.content))
        status, body = next(replies)
        return httpx2.Response(status, json=body)

    client = anthropic.Anthropic(
        api_key="test", max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(respond))
    )
    return AnthropicTextModel(client=client, model_id="claude-haiku-5-5", effort="low", cache_ttl=cache_ttl)


def _error(status: int, error_type: str, error_code: str | None = None) -> AnthropicTextModel:
    error = {"type": error_type, "message": "no"}
    if error_code:
        error["details"] = {"error_code": error_code}
    return _model(status, {"type": "error", "error": error})


class AnthropicTextModelTests(SimpleTestCase):
    def test_a_pdf_is_sent_as_a_document_and_a_picture_as_an_image(self) -> None:
        sent: list[dict] = []
        files = (Attachment("application/pdf", b"%PDF"), Attachment("image/png", b"png"))
        request = StructuredRequest(system="s", user="u", schema=Answer, max_tokens=100, attachments=files)

        _replaying([(200, _message(json.dumps({"text": "ok"})))], sent).generate_structured(request)

        blocks = sent[0]["messages"][0]["content"]
        self.assertEqual([block["type"] for block in blocks], ["document", "image", "text"])
        self.assertEqual(blocks[0]["source"]["media_type"], "application/pdf")

    def test_the_context_comes_first_and_is_cached_with_the_system_prompt(self) -> None:
        # The context must sit right after the system prompt, both with the route's TTL, or the cache never hits.
        sent: list[dict] = []
        request = StructuredRequest(system="s", user="u", schema=Answer, max_tokens=100, context="family")

        _replaying([(200, _message(json.dumps({"text": "ok"})))], sent, cache_ttl="1h").generate_structured(request)

        cache = {"type": "ephemeral", "ttl": "1h"}
        self.assertEqual(sent[0]["system"][0]["cache_control"], cache)
        self.assertEqual(
            sent[0]["messages"][0]["content"],
            [{"type": "text", "text": "family", "cache_control": cache}, {"type": "text", "text": "u"}],
        )

    def test_parses_the_answer_and_its_usage(self) -> None:
        result = _model(200, _message(json.dumps({"text": "Привет"}))).generate_structured(REQUEST)

        self.assertEqual(result.value, Answer(text="Привет"))
        self.assertEqual(result.usage, TokenUsage(input_tokens=120, output_tokens=30, cache_read_tokens=100))

    def test_a_refusal_keeps_its_usage_for_the_budget(self) -> None:
        with self.assertRaises(InvalidOutput) as context:
            _model(200, _message("Не могу с этим помочь.", stop_reason="refusal")).generate_structured(REQUEST)
        self.assertEqual(context.exception.usage.output_tokens, 30)

    def test_a_spend_limit_means_out_of_funds_not_retry(self) -> None:
        # The SDK makes this a RateLimitError; the bot must stop, not try again in a minute.
        model = _error(429, "rate_limit_error", "enforced_spend_limit_reached")

        with self.assertRaises(OutOfFunds):
            model.generate_structured(REQUEST)

    def test_a_paused_search_is_resumed_and_both_turns_are_billed(self) -> None:
        found = {"type": "web_search_tool_result", "tool_use_id": "srvtoolu_1", "content": []}
        answer = {"type": "text", "text": json.dumps({"text": "+6, дождь"})}
        sent: list[dict] = []
        model = _replaying(
            [(200, _search_turn([SEARCH], "pause_turn")), (200, _search_turn([found, answer], "end_turn"))], sent
        )

        result = model.generate_structured(SEARCH_REQUEST)

        self.assertEqual(result.value, Answer(text="+6, дождь"))
        self.assertEqual(result.usage, TokenUsage(input_tokens=2000, output_tokens=100, web_searches=2))
        # The resume sends the paused turn back unchanged, in the same code container.
        self.assertEqual(sent[1]["messages"][1], {"role": "assistant", "content": [SEARCH]})
        self.assertEqual(sent[1]["container"], "container_1")
        self.assertEqual(sent[0]["tools"][0]["max_uses"], 3)

    def test_a_failed_resume_still_carries_the_billed_search_turn(self) -> None:
        overloaded = {"type": "error", "error": {"type": "overloaded_error", "message": "busy"}}
        model = _replaying([(200, _search_turn([SEARCH], "pause_turn")), (529, overloaded)], [])

        with self.assertRaises(ProviderUnavailable) as context:
            model.generate_structured(SEARCH_REQUEST)
        self.assertEqual(context.exception.usage, TokenUsage(input_tokens=1000, output_tokens=50, web_searches=1))
