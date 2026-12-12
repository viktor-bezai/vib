import json

from django.test import SimpleTestCase

import anthropic
import httpx2
from pydantic import BaseModel

from family_bot.ai.ports import InvalidOutput, OutOfFunds, StructuredRequest, TokenUsage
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
    return AnthropicTextModel(client=client, model_id="claude-haiku-5-5", effort="low")


def _error(status: int, error_type: str, error_code: str | None = None) -> AnthropicTextModel:
    error = {"type": error_type, "message": "no"}
    if error_code:
        error["details"] = {"error_code": error_code}
    return _model(status, {"type": "error", "error": error})


class AnthropicTextModelTests(SimpleTestCase):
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
