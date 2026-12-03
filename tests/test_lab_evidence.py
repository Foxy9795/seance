"""Stress and integration tests for the Verification Bench and custom loan runner."""
from hashlib import sha256
import json
import random

from fastapi.testclient import TestClient
from hypothesis import given, settings, strategies as st
import pytest
import yaml

from seance import compose_lab, format_lab
from seance.api import app
from seance.lab_challenge import run
from seance.lab_evidence import review
from seance.recorder import cobc_available

client = TestClient(app, base_url="http://127.0.0.1:8000")
TOKEN = {"X-Seance-Token": app.state.token}
FORMATS = ("json", "yaml", "toml")


@pytest.mark.parametrize("source,target", [(a,b) for a in FORMATS for b in FORMATS])
def test_data_pairings(source, target):
    value = '{"label":"café","ok":true,"config":{"order":[1,2,3]},"n":-0.0}'
    a, b = [format_lab.convert("json", k, value)["artifact"] for k in (source, target)]
    evidence = review(source, target, a, b)
    assert evidence["receipt"]["matched"]
    assert evidence["receipt"]["source_sha256"] == sha256(a.encode("utf-8")).hexdigest()
    assert evidence["receipt"]["candidate_sha256"] == sha256(b.encode("utf-8")).hexdigest()
    assert not evidence["changes"] and not evidence["omitted"]


def test_precise_fields_and_redacted_receipt():
    evidence = review("json","yaml",'{"a/b~":[0,-0.0],"remove":"SECRET-VALUE","type":true}',
                      '"a/b~": [0, 0.0]\nnew: 9\ntype: 1\n')
    assert [(r["path"],r["change"]) for r in evidence["changes"]] == [
        ("/a~1b~0/1","Value changed"),("/new","Added"),("/remove","Removed"),("/type","Type changed")]
    assert evidence["receipt"]["differences"] == 4
    exported = json.dumps(evidence["receipt"])
    assert all(t not in exported for t in ("SECRET-VALUE", "/remove", "before"))


def test_root_type_and_difference_limit():
    root = review("json","json","null","[null]")
    assert root["changes"][0]["path"] == "" and root["changes"][0]["change"] == "Type changed"
    diff = review("json","json",json.dumps([0]*500),json.dumps([1]*500))
    assert len(diff["changes"]) == 60 and diff["omitted"] == 440 and diff["receipt"]["differences"] == 500


@pytest.mark.parametrize("target,candidate", [
    ("yaml","a: 1\na: 2"),("yaml","a: &x 1\nb: *x"),("toml","n = 2024-01-01"),
    ("json","{not json}"),("json",'{"n":0.123456789123456789}'),("compose","{}")])
def test_invalid_candidate_suppresses_receipt(target,candidate):
    r = client.post("/api/lab/evidence", headers=TOKEN, json={
        "source":"json","target":target,"text":'{"rev":1}',"candidate":candidate})
    assert r.status_code == 422 and "receipt" not in r.json()


def test_compose_detects_new_mapping_without_deploying():
    manifest = compose_lab.SAMPLE
    artifact = compose_lab.convert(manifest)["artifact"]
    assert review("kubernetes","compose",manifest,artifact)["receipt"]["matched"]
    candidate = yaml.safe_load(artifact)
    name = next(iter(candidate["services"]))
    candidate["services"][name]["ports"] = ["9000:80"]
    diff = review("kubernetes","compose",manifest,yaml.safe_dump(candidate))
    assert [(x["path"],x["change"]) for x in diff["changes"]] == [(f"/services/{name}/ports","Added")]
    assert "not run" in diff["receipt"]["scope"]


scalar = st.none() | st.booleans() | st.integers(-10_000,10_000) | st.text(max_size=16)
data = st.recursive(scalar, lambda x: st.lists(x,max_size=4) |
                    st.dictionaries(st.text(min_size=1,max_size=6),x,max_size=4),max_leaves=14)


@given(data,data)
@settings(max_examples=150, deadline=None, derandomize=True)
def test_generated_artifacts(a,b):
    got = review("json","json",json.dumps(a),json.dumps(b))
    wanted = json.dumps(a,sort_keys=True) == json.dumps(b,sort_keys=True)
    assert got["receipt"]["matched"] == wanted
    assert bool(got["changes"]) == (not wanted)


def test_missing_token():
    for path,payload in [("evidence",{}),("scenario",{"cents":1,"months":2,"rate":0})]:
        assert client.post("/api/lab/"+path,json=payload).status_code == 403


@pytest.mark.parametrize("field,value",[("cents",-1),("cents",10**9),("cents","300"),("rate",10**5),
                                         ("months",1000),("months",1.5),("months",True)])
def test_custom_validation(field,value):
    body = {"cents":3,"rate":0,"months":2,field:value}
    assert client.post("/api/lab/scenario",headers=TOKEN,json=body).status_code == 422


needs_cobol = pytest.mark.skipif(not cobc_available(),reason="GnuCOBOL unavailable")


@needs_cobol
@pytest.mark.parametrize("cents,rate,months",[(3,0,2),(1500000,525,36),(120000,0,0),(0,0,1),(999999999,99999,999)])
def test_live_custom_loan(cents,rate,months):
    r = client.post("/api/lab/scenario",headers=TOKEN,json={"cents":cents,"rate":rate,"months":months})
    assert r.status_code == 200,r.text
    row, = r.json()["rows"]
    assert row["input"] == f"CUSTOM  {cents:09d}{rate:05d}{months:03d}"
    assert row["cobol"]["record"] and row["checked_port"]["matched"],row


@needs_cobol
def test_seeded_loan_matrix():
    rng = random.Random(20261203)
    inputs = [(0,0,0),(1,0,1),(25,0,2),(999999999,0,1),(999999999,99999,999)]
    inputs += [(rng.randrange(0,100_000_000),rng.choice([0,1,525,99999,rng.randrange(0,3000)]),
                rng.choice([0,1,2,999,rng.randrange(1,361)])) for _ in range(140)]
    result = run([("Matrix","",f"ROW{i:05d}",*args) for i,args in enumerate(inputs)])
    assert len(result["rows"]) == 145
    assert sum(row["first_draft"]["matched"] for row in result["rows"]) < 145
    different = [row for row in result["rows"] if not row["checked_port"]["matched"]]
    assert not different,different[:3]
