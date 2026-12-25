"""Extract notes with Gemini, from the ai.engineer transcript or else from the public YouTube URL."""

import logging
import re
import time

import httpx
import httpx2
from google import genai
from google.genai import errors, types
from pydantic import ValidationError

from digest.extractors.base import CreditsExhausted, ModelUnavailable, QuotaExhausted
from digest.extractors.prompt import PROMPT, TRANSCRIPT_SOURCE, VIDEO_SOURCE
from digest.extractors.transcript import fetch_transcript
from digest.models import Digest, Moment, Notes, Video

log = logging.getLogger(__name__)
# The SDK can use either HTTP library, so catch the network errors of both.
NETWORK_ERRORS = (httpx.TransportError, httpx2.TransportError)
OVERLOADED = (429, 500, 502, 503, 504)
RETRY_WAITS = (30, 90)  # seconds between attempts on one model
TIMESTAMP = re.compile(r"(\d+:)?\d{1,3}:\d{2}")


def create_client(api_key: str) -> genai.Client:
    # One attempt per call: the extractor controls retries and the model fallback.
    options = types.HttpOptions(timeout=300_000, retry_options=types.HttpRetryOptions(attempts=1))
    return genai.Client(api_key=api_key, http_options=options)


def valid_moments(moments: list[Moment], duration_s: int) -> list[Moment]:
    """Drop timestamps that are malformed or beyond the end of the video."""
    return [m for m in moments if TIMESTAMP.fullmatch(m.timestamp) and m.seconds <= duration_s]


class GeminiExtractor:
    def __init__(self, client: genai.Client, models: tuple[str, ...], sleep=time.sleep):
        self._client = client
        self._models = models
        self._sleep = sleep
        self._out_of_quota: set[str] = set()

    def extract(self, video: Video) -> Digest:
        failure: Exception | None = None
        for model in self._models:
            if model in self._out_of_quota:
                continue
            try:
                notes = self._with_retries(model, video)
            except (errors.APIError, *NETWORK_ERRORS, ValidationError) as error:
                if isinstance(error, errors.APIError) and error.code == 402:
                    # All models use the same account, so the fallback cannot help.
                    raise CreditsExhausted(
                        "Gemini has no prepaid credits left. Add credits in AI Studio."
                    ) from error
                if isinstance(error, errors.APIError) and error.code == 429 and "PerDay" in str(error):
                    self._out_of_quota.add(model)
                elif isinstance(error, errors.APIError) and error.code in (400, 401, 403):
                    raise
                elif isinstance(error, errors.APIError) and error.code in OVERLOADED:
                    # The backup makes much thinner notes, so a later run is better.
                    raise ModelUnavailable(str(error)[:200]) from error
                else:
                    failure = error
                log.warning("%s failed on %s: %s", model, video.id, str(error)[:200])
                continue
            notes.key_moments = valid_moments(notes.key_moments, video.duration_s)
            notes.slides = valid_moments(notes.slides, video.duration_s)
            return Digest(video=video, notes=notes, model=model)
        if failure is None:
            raise QuotaExhausted("All models reached the daily quota.")
        if isinstance(failure, ValidationError):
            raise failure  # a bad response counts as a failed attempt for this video
        raise ModelUnavailable(str(failure)[:200])

    def _with_retries(self, model: str, video: Video) -> Notes:
        for wait in RETRY_WAITS:
            try:
                return self._generate(model, video)
            except errors.APIError as error:
                if error.code not in OVERLOADED or "PerDay" in str(error):
                    raise
            except (*NETWORK_ERRORS, ValidationError):
                pass  # timeouts and empty or cut-off responses are often temporary
            self._sleep(wait)
        return self._generate(model, video)

    def _generate(self, model: str, video: Video) -> Notes:
        transcript = fetch_transcript(video.id)
        log.info("Source for %s: %s", video.id, "transcript" if transcript else "video")
        if transcript:
            source, talk = TRANSCRIPT_SOURCE, types.Part(text=transcript)
        else:
            source, talk = VIDEO_SOURCE, types.Part(file_data=types.FileData(file_uri=video.url))
        stream = self._client.models.generate_content_stream(
            model=model,
            contents=types.Content(
                role="user",
                parts=[talk, types.Part(text=PROMPT.format(source=source, title=video.title))],
            ),
            config=types.GenerateContentConfig(
                response_mime_type="application/json",
                response_schema=Notes,
                media_resolution=types.MediaResolution.MEDIA_RESOLUTION_LOW,
            ),
        )
        text = "".join(chunk.text or "" for chunk in stream)
        return Notes.model_validate_json(text)
