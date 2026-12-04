"""Proof Lab HTTP wiring. Nothing in Proof Lab sends data off this computer."""
import pytest
from fastapi.testclient import TestClient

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
    assert "providers" not in catalog
    data = {"source": "kubernetes", "target": "compose", "text": catalog["kubernetes"]}
    result = client.post("/api/lab/convert", json=data, headers=token).json()
    assert result["verified"] and "no container was started" in result["scope"]
    assert client.post("/api/lab/convert", json={**data, "target": "yaml"}, headers=token).status_code == 422


def test_there_is_no_provider_review_route():
    """The optional OpenAI/Claude review was removed from the build (docs/DECISIONS.md, D3)."""
    data = {"provider": "openai", "confirmation": True, "source": "the input", "result": "the output"}
    assert client.post("/api/lab/review", json=data, headers=token).status_code in (404, 405)


@pytest.mark.skipif(not cobc_available(), reason="GnuCOBOL is not installed")
def test_challenge():
    r = client.post("/api/lab/challenge", json={}, headers=token)
    assert r.status_code == 200, r.text
    data = r.json()
    assert [row["first_draft"]["matched"] for row in data["rows"]] == [True, False, False], data
    assert all(row["checked_port"]["matched"] for row in data["rows"]), data
    assert "ZeroDivisionError" in data["rows"][2]["first_draft"]["error"]
    assert len(data["source_hashes"]) == 5
