from django.test import SimpleTestCase

import httpx2
import openai

from family_bot.ai.ports import Attachment, OutOfFunds, ProviderUnavailable, TranscriptionRequest
from family_bot.ai.providers import OpenAISpeechModel

REQUEST = TranscriptionRequest(audio=Attachment(media_type="audio/ogg", data=b"opus"), duration_seconds=14)


def _model(status: int, body: dict) -> OpenAISpeechModel:
    """The adapter on a real SDK client whose HTTP layer returns a fixed response."""
    transport = httpx2.MockTransport(lambda request: httpx2.Response(status, json=body))
    client = openai.OpenAI(api_key="test", max_retries=0, http_client=openai.DefaultHttpxClient(transport=transport))
    return OpenAISpeechModel(client=client, model_id="gpt-transcribe")


def _error(code: str) -> dict:
    return {"error": {"message": "no", "type": "insufficient_quota", "code": code}}


class OpenAISpeechModelTests(SimpleTestCase):
    def test_bills_the_length_the_api_heard(self) -> None:
        body = {"text": " Купи хлеб. ", "usage": {"type": "duration", "seconds": 14.2}}

        result = _model(200, body).transcribe(REQUEST)

        self.assertEqual((result.text, result.usage.audio_seconds), ("Купи хлеб.", 15))

    def test_no_credit_means_out_of_funds_not_retry(self) -> None:
        with self.assertRaises(OutOfFunds):
            _model(429, _error("insufficient_quota")).transcribe(REQUEST)
        with self.assertRaises(ProviderUnavailable):
            _model(429, _error("rate_limit_exceeded")).transcribe(REQUEST)
