"""The live demo must respond to real repairs, not a scripted scoreboard."""
from fastapi.testclient import TestClient
import pytest

from seance.api import app
from seance.recorder import cobc_available
from seance.repair_replay import generated_cases

client = TestClient(app, base_url="http://127.0.0.1")
token = {"X-Seance-Token": app.state.token}
needs_cobol = pytest.mark.skipif(not cobc_available(), reason="GnuCOBOL unavailable")


def test_seeded_cases_are_bounded_unique_and_repeatable():
    signatures = set()
    for seed in range(100):
        rows = generated_cases(seed)
        assert rows == generated_cases(seed)
        assert len(rows) == 16 and len({r[2] for r in rows}) == 16
        assert all(len(i) == 8 and 0 <= c <= 999_999_999 and 0 <= r <= 99_999 and 0 <= m <= 999 for _, _, i, c, r, m in rows)
        signatures.add(tuple(r[3:] for r in rows))
    assert len(signatures) == 100


@pytest.mark.parametrize("payload", [
    {"rounding":1,"error_status":True}, {"rounding":True,"error_status":True,"seed":-1},
    {"rounding":True,"error_status":True,"seed":1000000},
    {"rounding":True,"error_status":True,"seed":"2"}, {"rounding":True,"error_status":True,"candidate":"arbitrary"}])
def test_only_safe_flags_and_seed_accepted(payload):
    assert client.post("/api/lab/repair",json=payload).status_code == 403
    assert client.post("/api/lab/repair",json=payload,headers=token).status_code == 422


@needs_cobol
@pytest.mark.parametrize("rounding,status,expected", [(False,False,[True,False,False]),
    (True,False,[True,True,False]), (False,True,[True,False,True]), (True,True,[True,True,True])])
def test_two_repairs_are_independent(rounding,status,expected):
    r = client.post("/api/lab/repair",json={"rounding":rounding,"error_status":status},headers=token)
    assert r.status_code == 200,r.text
    result = r.json()
    assert [row["candidate"]["matched"] for row in result["rows"]] == expected
    assert result["matches"] == sum(expected)
    assert len(result["candidate_sha256"]) == 64 and len(result["reference_sha256"]) == 3


@needs_cobol
@pytest.mark.parametrize("seed",[0,73019,999999])
def test_seeded_runs_have_live_evidence_and_exact_inputs(seed):
    r = client.post("/api/lab/repair",json={"rounding":True,"error_status":True,"seed":seed},headers=token)
    assert r.status_code == 200,r.text
    result = r.json()
    expected = [f"{i}{c:09d}{rate:05d}{m:03d}" for _,_,i,c,rate,m in generated_cases(seed)]
    assert result["seed"] == seed and [row["input"] for row in result["rows"]] == expected
    assert result["matches"] == 16
    assert all(row["cobol"]["record"] == row["candidate"]["record"] for row in result["rows"])


@needs_cobol
def test_replay_receipt_reproduces_and_binds_variant():
    payload = {"rounding":True,"error_status":False,"seed":71}
    a = client.post("/api/lab/repair",headers=token,json=payload).json()
    b = client.post("/api/lab/repair",headers=token,json=payload).json()
    c = client.post("/api/lab/repair",headers=token,json={**payload,"error_status":True}).json()
    assert a == b and a["matches"] < c["matches"] == 16
    assert a["candidate_sha256"] != c["candidate_sha256"]
    assert a["reference_sha256"] == c["reference_sha256"]
    assert [row["input"] for row in a["rows"]] == [row["input"] for row in c["rows"]]
