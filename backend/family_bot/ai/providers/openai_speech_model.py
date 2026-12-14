"""The OpenAI adapter for SpeechModel. The only module that imports the `openai` SDK."""

import math

import openai

from family_bot.ai.ports import (
    AIError,
    OutOfFunds,
    ProviderUnavailable,
    TokenUsage,
    TranscriptionRequest,
    TranscriptionResult,
)

# The API knows a recording's format by its file name.
_FILE_NAMES = {
    "audio/ogg": "voice.ogg",
    "audio/mpeg": "voice.mp3",
    "audio/mp4": "voice.m4a",
    "video/mp4": "video.mp4",
}
# OpenAI's code for an account with no credit left, sent as a 429 like a rate limit.
_NO_CREDIT = "insufficient_quota"
_UNAVAILABLE = (openai.RateLimitError, openai.APIConnectionError, openai.InternalServerError)


class OpenAISpeechModel:
    """Adapter: a SpeechModel on OpenAI's transcription API."""

    def __init__(self, client: openai.OpenAI, model_id: str) -> None:
        self._client = client
        self._model_id = model_id

    @property
    def model_id(self) -> str:
        return self._model_id

    def transcribe(self, request: TranscriptionRequest) -> TranscriptionResult:
        audio = request.audio
        file_name = _FILE_NAMES.get(audio.media_type)
        if file_name is None:
            raise AIError(f"no transcription for {audio.media_type}")
        try:
            response = self._client.audio.transcriptions.create(
                model=self._model_id, file=(file_name, audio.data, audio.media_type)
            )
        except openai.RateLimitError as error:
            if error.code == _NO_CREDIT:
                raise OutOfFunds(str(error)) from error
            raise ProviderUnavailable(str(error)) from error
        except _UNAVAILABLE as error:
            raise ProviderUnavailable(str(error)) from error
        except openai.OpenAIError as error:
            raise AIError(str(error)) from error
        # Billed by the minute: the API's own length when it gives one, else the messenger's.
        seconds = response.usage.seconds if response.usage and response.usage.type == "duration" else None
        billed = math.ceil(seconds) if seconds is not None else request.duration_seconds
        return TranscriptionResult(
            text=response.text.strip(), usage=TokenUsage(0, 0, audio_seconds=billed), model_id=self._model_id
        )
