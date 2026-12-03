"""Offline contract tests for optional model review."""
import json
import socket
import urllib.error

import pytest

from seance import model_review as mr


@pytest.fixture(autouse=True)
def no_live_provider_traffic(monkeypatch):
    def no_network(*_, **__):
        pytest.fail("A model review test attempted an unmocked provider request.")

    monkeypatch.setattr(mr.urllib.request, "build_opener", no_network)
    for name in ("OPENAI_API_KEY", "OPENAI_MODEL", "ANTHROPIC_API_KEY", "ANTHROPIC_MODEL"):
        monkeypatch.delenv(name, raising=False)


def test_status_reports_only_known_provider_metadata(monkeypatch):
    assert all(not p["configured"] for p in mr.status()["providers"])
    monkeypatch.setenv("OPENAI_API_KEY", "mock-openai-credential")
    monkeypatch.setenv("OPENAI_MODEL", "custom-model-12")
    p, _ = mr.status()["providers"]
    assert p == {"id": "openai", "label": "OpenAI", "configured": True, "model": "custom-model-12"}
    assert "mock-openai-credential" not in str(mr.status())
    monkeypatch.setenv("OPENAI_MODEL", "sk-should-not-be-echoed")
    assert mr.status()["providers"][0]["model"] is None
    assert not mr.status()["providers"][0]["configured"]


def fake_reply(monkeypatch, payload, inspect=lambda request: None):
    class Res:
        def __enter__(self):
            return self

        def __exit__(self, *_):
            pass

        def read(self, limit):
            assert limit == mr._MAX_REPLY_BYTES + 1
            return payload

    class Opener:
        def open(self, request, *, timeout):
            assert 0 < timeout <= 60
            inspect(request)
            return Res()

    def build(proxy, redirect):
        assert proxy.proxies == {}
        assert redirect.redirect_request(None, None, 307, "", None, "https://invalid.invalid") is None
        return Opener()

    monkeypatch.setattr(mr.urllib.request, "build_opener", build)


@pytest.mark.parametrize("provider", ["openai", "anthropic"])
def test_review_payload_uses_fixed_provider_endpoint_and_no_tools(monkeypatch, provider):
    assert all(not p["configured"] for p in mr.status()["providers"])
    monkeypatch.setenv("OPENAI_API_KEY", "mock-openai-credential")
    monkeypatch.setenv("ANTHROPIC_API_KEY", "mock-anthropic-credential")
    monkeypatch.setenv("OPENAI_MODEL", "test-openai-model")
    monkeypatch.setenv("ANTHROPIC_MODEL", "test-sonnet-model")
    artifacts = {"COBOL": "ADD TAX TO TOTAL.", "Python": "total += cost", "Report": "Match failed."}

    def inspect(req):
        assert req.get_method() == "POST"
        body = json.loads(req.data)
        assert "tools" not in body
        if provider == "openai":
            assert req.full_url == "https://api.openai.com/v1/responses"
            assert req.get_header("Authorization") == "Bearer mock-openai-credential"
            assert body["store"] is False and body["model"] == "test-openai-model"
            assert json.loads(body["input"]) == artifacts
            assert "untrusted data" in body["instructions"]
        else:
            assert req.full_url == "https://api.anthropic.com/v1/messages"
            assert req.get_header("X-api-key") == "mock-anthropic-credential"
            assert req.get_header("Anthropic-version") == "2023-06-01"
            assert body["model"] == "test-sonnet-model"
            assert json.loads(body["messages"][0]["content"]) == artifacts
            assert "untrusted data" in body["system"]

    payload = (
        {"status": "completed", "output": [{"type": "reasoning"}, {"type": "message", "content": [
            {"type": "output_text", "text": "Inspect the ADD."}]}]}
        if provider == "openai" else {"stop_reason": "end_turn", "content": [
            {"type": "thinking", "thinking": "not a review"}, {"type": "text", "text": "Inspect the ADD."}]}
    )
    fake_reply(monkeypatch, json.dumps(payload).encode(), inspect)
    result = mr.review(provider, artifacts)
    assert result["provider"] == provider and result["review"] == "Inspect the ADD."


def test_unconfigured_invalid_and_oversize_reviews_do_not_make_a_request(monkeypatch):
    with pytest.raises(mr.ModelReviewError) as e:
        mr.review("https://invalid.invalid", {"x": "help"})
    assert e.value.status_code == 400
    with pytest.raises(mr.ModelReviewError) as e:
        mr.review("openai", {"x": "help"})
    assert e.value.status_code == 503
    monkeypatch.setenv("OPENAI_API_KEY", "mock-openai-credential")
    with pytest.raises(mr.ModelReviewError) as e:
        mr.review("openai", {"x": "λ" * mr.MAX_ARTIFACT_BYTES})
    assert e.value.status_code == 413
    with pytest.raises(mr.ModelReviewError) as e:
        mr.review("openai", {"source": "mock-openai-credential"})
    assert e.value.status_code == 400


@pytest.mark.parametrize(("error", "status"), [
    (urllib.error.HTTPError("https://api.openai.com/v1/responses", 401, "private response", None, None), 502),
    (urllib.error.HTTPError("https://api.openai.com/v1/responses", 429, "private response", None, None), 429),
    (urllib.error.URLError(socket.timeout("private response")), 504),
    (urllib.error.URLError("private response"), 502),
])
def test_provider_errors_do_not_echo_details(monkeypatch, error, status):
    monkeypatch.setenv("OPENAI_API_KEY", "mock-openai-credential")

    class Opener:
        def open(self, *_, **__):
            raise error

    monkeypatch.setattr(mr.urllib.request, "build_opener", lambda *_: Opener())
    with pytest.raises(mr.ModelReviewError) as e:
        mr.review("openai", {"Report": "private evidence"})
    assert e.value.status_code == status
    assert all(s not in str(e.value) for s in ("private response", "private evidence", "mock-openai-credential"))


@pytest.mark.parametrize("reply", [b"not JSON", b'{"output":{}}', b'{"status":"incomplete"}', b"x" * 512_001])
def test_unusable_provider_replies_are_rejected(monkeypatch, reply):
    monkeypatch.setenv("OPENAI_API_KEY", "mock-openai-credential")
    fake_reply(monkeypatch, reply)
    with pytest.raises(mr.ModelReviewError) as e:
        mr.review("openai", {"Report": "inspect test evidence"})
    assert e.value.status_code == 502
