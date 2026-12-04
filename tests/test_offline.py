"""Nothing leaves this computer: with every connection to a non-loopback address blocked, the app's main routes still work.

The guard covers this Python process (the app and its routes). The compiled COBOL and the Python checks run as child
processes; they make no network calls either, but this test does not intercept them."""
import socket

import pytest
from fastapi.testclient import TestClient

from seance.recorder import cobc_available

LOOPBACK = {"127.0.0.1", "::1", "localhost", "testserver"}


@pytest.fixture
def offline(monkeypatch):
    attempts = []
    real_connect, real_connect_ex, real_getaddrinfo = socket.socket.connect, socket.socket.connect_ex, socket.getaddrinfo

    def _blocked(address) -> bool:
        host = address[0] if isinstance(address, tuple) else address
        return isinstance(host, (str, bytes)) and (host.decode() if isinstance(host, bytes) else host) not in LOOPBACK

    def connect(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and _blocked(address):
            attempts.append(address)
            raise OSError(f"network blocked by the test: {address!r}")
        return real_connect(self, address)

    def connect_ex(self, address):
        if self.family in (socket.AF_INET, socket.AF_INET6) and _blocked(address):
            attempts.append(address)
            return 111
        return real_connect_ex(self, address)

    def getaddrinfo(host, *args, **kwargs):
        if host is not None and _blocked((host,)):
            attempts.append(host)
            raise socket.gaierror(f"network blocked by the test: {host!r}")
        return real_getaddrinfo(host, *args, **kwargs)

    monkeypatch.setattr(socket.socket, "connect", connect)
    monkeypatch.setattr(socket.socket, "connect_ex", connect_ex)
    monkeypatch.setattr(socket, "getaddrinfo", getaddrinfo)
    return attempts


def test_the_guard_really_blocks_the_internet(offline):
    with pytest.raises(OSError):
        socket.create_connection(("example.com", 443), timeout=2)
    assert offline


def test_the_app_works_with_the_network_blocked(offline):
    from seance.api import app

    client = TestClient(app, base_url="http://127.0.0.1")
    token = {"X-Seance-Token": app.state.token}
    for path in ("/", "/lab", "/api/about", "/api/programs", "/api/samples", "/api/lab/catalog"):
        assert client.get(path).status_code == 200, path
    r = client.post("/api/lab/convert", json={"source": "json", "target": "yaml", "text": '{"revision": 3}'}, headers=token)
    assert r.status_code == 200 and r.json()["verified"]
    assert not offline, f"the app tried to reach {offline}"


@pytest.mark.skipif(not cobc_available(), reason="GnuCOBOL is not installed")
def test_repair_replay_runs_the_real_cobol_with_the_network_blocked(offline):
    from seance.api import app

    client = TestClient(app, base_url="http://127.0.0.1")
    r = client.post("/api/lab/repair", json={"rounding": True, "error_status": True, "seed": 7}, headers={"X-Seance-Token": app.state.token})
    assert r.status_code == 200, r.text
    assert not offline, f"the app tried to reach {offline}"
