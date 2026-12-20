import pytest

from utils import genai_compat as gc


class FakeResponse:
    text = "fine"


class FlakyModels:
    """Fails with the given errors first, then answers."""

    def __init__(self, errors):
        self.errors, self.calls = list(errors), 0

    def generate_content(self, **kwargs):
        self.calls += 1
        if self.errors:
            raise self.errors.pop(0)
        return FakeResponse()


class FakeClient:
    def __init__(self, errors):
        self.models = FlakyModels(errors)


class ServiceError(Exception):
    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _setup(monkeypatch, errors):
    client, sleeps = FakeClient(errors), []
    monkeypatch.setattr(gc, "_client", lambda timeout_ms: client)
    monkeypatch.setattr(gc.time, "sleep", lambda seconds: sleeps.append(seconds))
    return client, sleeps


def test_retries_temporary_errors_then_succeeds(monkeypatch):
    client, sleeps = _setup(monkeypatch, [ServiceError(503, "high demand"), ServiceError(503, "high demand")])
    assert gc.GenerativeModel("m").generate_content("hi").text == "fine"
    assert client.models.calls == 3
    assert sleeps == [3, 8]


def test_permanent_errors_are_not_retried(monkeypatch):
    client, sleeps = _setup(monkeypatch, [ServiceError(400, "bad request")])
    with pytest.raises(ServiceError):
        gc.GenerativeModel("m").generate_content("hi")
    assert client.models.calls == 1 and sleeps == []


def test_gives_up_after_all_retries(monkeypatch):
    errors = [ServiceError(503, "high demand") for _ in range(10)]
    client, sleeps = _setup(monkeypatch, errors)
    with pytest.raises(ServiceError):
        gc.GenerativeModel("m").generate_content("hi")
    assert client.models.calls == 4          # first try plus three retries
    assert sleeps == [3, 8, 20]


def test_is_transient_classification():
    assert gc._is_transient(ServiceError(503, "x"))
    assert gc._is_transient(ServiceError(429, "x"))
    assert gc._is_transient(Exception("503 UNAVAILABLE. This model is currently experiencing high demand"))
    assert not gc._is_transient(ServiceError(404, "model not found"))
    assert not gc._is_transient(ValueError("something else"))