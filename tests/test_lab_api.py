"""Proof Lab HTTP wiring; provider traffic is mocked."""
import pytest
from fastapi.testclient import TestClient

from seance import model_review
from seance.api import app
from seance.recorder import cobc_available

client = TestClient(app, base_url="http://127.0.0.1")
token = {"X-Seance-Token": app.state.token}


def test_lab_page():
    r = client.get("/lab")
    assert r.status_code == 200 and r.headers["cache-control"] == "no-store"
    assert "Proof Lab" in r.text and app.state.token in r.text
    root = client.get("/")
    assert root.text == r.text
    assert 'href="#/lab"' in root.text and 'id="vLab"' in root.text
    assert root.text.count("<!doctype html>") == 1 and root.text.count('id="main"') == 1
    assert "__LAB_STYLE__" not in root.text and "__LAB_VIEW__" not in root.text


@pytest.mark.parametrize(("source", "target", "data"), [
    ("json", "yaml", '{"revision":3}'), ("json", "toml", '{"revision":3}'),
    ("yaml", "json", "revision: 3"), ("yaml", "toml", "revision: 3"),
    ("toml", "json", "revision = 3"), ("toml", "yaml", "revision = 3"),
])
def test_convert(source, target, data):
    r = client.post("/api/lab/convert", json={"source": source, "target": target, "text": data}, headers=token)
    assert r.status_code == 200, r.text
    assert r.json()["verified"] and "revision" in r.json()["artifact"]


def test_compose_catalog_sample():
    catalog = client.get("/api/lab/catalog").json()
    assert {p["id"] for p in catalog["providers"]} == {"openai", "anthropic"}
    data = {"source": "kubernetes", "target": "compose", "text": catalog["kubernetes"]}
    result = client.post("/api/lab/convert", json=data, headers=token).json()
    assert result["verified"] and "no container was started" in result["scope"]
    assert client.post("/api/lab/convert", json={**data, "target": "yaml"}, headers=token).status_code == 422


def test_confirmation_and_session_required(monkeypatch):
    calls = []

    def fake_review(provider, artifacts):
        calls.append((provider, artifacts))
        return {"provider": provider, "model": "fake", "review": "Advisory only."}

    monkeypatch.setattr(model_review, "review", fake_review)
    data = {"provider": "openai", "source": "the input", "result": "the output"}
    assert client.post("/api/lab/review", json={**data, "confirmation": True}).status_code == 403
    for confirmation in ({}, {"confirmation": False}):
        assert client.post("/api/lab/review", json={**data, **confirmation}, headers=token).status_code == 422
    assert not calls
    r = client.post("/api/lab/review", json={**data, "confirmation": True}, headers=token)
    assert r.status_code == 200
    assert calls == [("openai", {"source": "the input", "result": "the output"})]


@pytest.mark.skipif(not cobc_available(), reason="GnuCOBOL is not installed")
def test_challenge():
    r = client.post("/api/lab/challenge", json={}, headers=token)
    assert r.status_code == 200, r.text
    data = r.json()
    assert [row["first_draft"]["matched"] for row in data["rows"]] == [True, False, False], data
    assert all(row["checked_port"]["matched"] for row in data["rows"]), data
    assert "ZeroDivisionError" in data["rows"][2]["first_draft"]["error"]
    assert len(data["source_hashes"]) == 5
