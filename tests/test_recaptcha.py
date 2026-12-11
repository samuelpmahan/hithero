"""BE5-2: the reCAPTCHA check has a timeout and fails cleanly. No database needed."""
import requests

from app import utils


class FakeResponse:
    def __init__(self, data):
        self._data = data

    def json(self):
        return self._data


def test_passes_a_timeout_and_reads_success(monkeypatch):
    calls = {}

    def fake_post(url, params=None, timeout=None):
        calls["timeout"] = timeout
        return FakeResponse({"success": True})

    monkeypatch.setattr(utils.requests, "post", fake_post)
    assert utils.verify_recaptcha("token") is True
    assert calls["timeout"] == utils.RECAPTCHA_TIMEOUT


def test_timeout_is_a_clean_failure(monkeypatch):
    def slow_post(*args, **kwargs):
        raise requests.Timeout("Google took too long")

    monkeypatch.setattr(utils.requests, "post", slow_post)
    assert utils.verify_recaptcha("token") is False


def test_unexpected_answer_is_a_clean_failure(monkeypatch):
    monkeypatch.setattr(utils.requests, "post", lambda *a, **k: FakeResponse({"error-codes": ["bad"]}))
    assert utils.verify_recaptcha("token") is False
