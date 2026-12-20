import pytest

from utils import genai_compat as gc


class FakeResponse:
    def __init__(self, text):
        self.text = text


class FakeModels:
    def __init__(self, text):
        self.text, self.calls = text, []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        return FakeResponse(self.text)


class FakeClient:
    def __init__(self, text="hello"):
        self.models = FakeModels(text)


def test_passes_model_prompt_and_config(monkeypatch):
    client, seen = FakeClient("ok"), {}

    def fake_client(timeout_ms):
        seen["timeout_ms"] = timeout_ms
        return client

    monkeypatch.setattr(gc, "_client", fake_client)
    model = gc.GenerativeModel(
        "some-model",
        generation_config={"temperature": 0, "response_mime_type": "application/json"},
    )
    result = model.generate_content("hi", request_options={"timeout": 30})

    call = client.models.calls[0]
    assert result.text == "ok"
    assert call["model"] == "some-model" and call["contents"] == "hi"
    assert call["config"].temperature == 0
    assert call["config"].response_mime_type == "application/json"
    assert seen["timeout_ms"] == 30000


def test_default_timeout_is_60_seconds(monkeypatch):
    seen = {}

    def fake_client(timeout_ms):
        seen["timeout_ms"] = timeout_ms
        return FakeClient()

    monkeypatch.setattr(gc, "_client", fake_client)
    gc.GenerativeModel("m").generate_content("hi")
    assert seen["timeout_ms"] == 60000


def test_empty_response_raises(monkeypatch):
    monkeypatch.setattr(gc, "_client", lambda timeout_ms: FakeClient(None))
    with pytest.raises(ValueError):
        gc.GenerativeModel("m").generate_content("hi")


def test_configure_sets_key_and_resets_clients(monkeypatch):
    monkeypatch.setitem(gc._state, "api_key", "old")
    monkeypatch.setitem(gc._clients, 1000, object())
    gc.configure(api_key="new")
    assert gc._state["api_key"] == "new" and gc._clients == {}


def test_client_uses_beta_api_version(monkeypatch):
    captured = {}

    class FakeGenai:
        class Client:
            def __init__(self, api_key, http_options):
                captured["api_key"], captured["options"] = api_key, http_options

    monkeypatch.setattr(gc, "_genai", FakeGenai)
    monkeypatch.setattr(gc, "_clients", {})
    monkeypatch.setitem(gc._state, "api_key", "k")
    gc._client(45000)
    assert captured["api_key"] == "k"
    assert captured["options"].api_version == "v1beta"
    assert captured["options"].timeout == 45000