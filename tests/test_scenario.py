"""A named Try Input test records actual COBOL output and can be replayed."""
import pytest

from seance.cases import describe_sets, load_set, record_sets
from seance.recorder import cobc_available
from seance.report import source_sha
from seance.samples import install
from seance.scenario import save


def test_scenario_rejects_stale_source_without_writing_any_evidence(tmp_path):
    install("payroll", tmp_path)
    original = describe_sets("payroll", tmp_path)
    with pytest.raises(ValueError, match="COBOL changed"):
        save("payroll", "Threshold", {"INPUT.DAT": []}, [], "0" * 16, tmp_path)
    assert describe_sets("payroll", tmp_path) == original


@pytest.mark.skipif(not cobc_available(), reason="requires GnuCOBOL")
def test_scenario_uses_real_cobol_and_is_not_duplicated_or_removed_by_rerecord(tmp_path):
    install("payroll", tmp_path)
    program = "payroll"
    files = {"INPUT.DAT": ["ABC001040199998"]}
    source = source_sha(program, tmp_path)
    saved = save(program, "Penny edge", files, [], source, tmp_path)
    assert saved["created"] and saved["label"] == "Try Input: Penny edge"
    assert not save(program, "Penny edge", files, [], source, tmp_path)["created"]
    assert len([s for s in describe_sets(program, tmp_path) if s["set"].startswith("yours-scenario-")]) == 1
    case, expected, meta = load_set(program, saved["set"], tmp_path)
    assert case.files["INPUT.DAT"].splitlines() == [files["INPUT.DAT"][0].encode()]
    assert b"04014920" in expected.outputs["OUTPUT.DAT"]
    assert meta["cobol_sha256"] == source and meta["records"] == 1
    record_sets(program, tmp_path)
    case2, expected2, meta2 = load_set(program, saved["set"], tmp_path)
    assert case2.files == case.files and expected2.outputs == expected.outputs and meta2["records"] == 1
