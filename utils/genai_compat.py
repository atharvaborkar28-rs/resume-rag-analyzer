"""Adapter so the rest of the project keeps its familiar calls
(configure, GenerativeModel(...).generate_content(...).text) while running on the
supported google-genai SDK, which replaces the retired google-generativeai package."""
import time

from google import genai as _genai
from google.genai import types as _types

from config import GOOGLE_API_KEY

# The "*-latest" model aliases are served on the beta API version. The new SDK
# defaults to the stable version, where they return 404.
API_VERSION = "v1beta"

# Seconds to wait before each retry when Google reports a temporary problem
# (for example 503 "high demand"). Three retries, so four attempts in total.
RETRY_WAITS = (3, 8, 20)
_TRANSIENT_CODES = {429, 500, 502, 503, 504}
_TRANSIENT_WORDS = ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED", "high demand", "overloaded")

_state = {"api_key": GOOGLE_API_KEY}
_clients = {}


def configure(api_key=None, **_ignored):
    if api_key:
        _state["api_key"] = api_key
        _clients.clear()


def _client(timeout_ms):
    if timeout_ms not in _clients:
        _clients[timeout_ms] = _genai.Client(
            api_key=_state["api_key"],
            http_options=_types.HttpOptions(api_version=API_VERSION, timeout=timeout_ms),
        )
    return _clients[timeout_ms]


def _is_transient(error):
    """True for problems that usually go away by themselves, so a retry makes sense."""
    if getattr(error, "code", None) in _TRANSIENT_CODES:
        return True
    return any(word in str(error) for word in _TRANSIENT_WORDS)


class _Result:
    def __init__(self, text):
        self.text = text


class GenerativeModel:
    def __init__(self, model_name, generation_config=None, **_ignored):
        self.model_name = model_name
        self.generation_config = dict(generation_config or {})

    def generate_content(self, prompt, request_options=None, **_ignored):
        timeout_s = (request_options or {}).get("timeout", 60)
        client = _client(int(timeout_s * 1000))
        config = _types.GenerateContentConfig(**self.generation_config)

        for attempt in range(len(RETRY_WAITS) + 1):
            try:
                response = client.models.generate_content(
                    model=self.model_name, contents=prompt, config=config
                )
                break
            except Exception as error:
                if attempt == len(RETRY_WAITS) or not _is_transient(error):
                    raise
                time.sleep(RETRY_WAITS[attempt])

        text = response.text
        if not text:
            raise ValueError("The model returned no text (the response may have been blocked).")
        return _Result(text)