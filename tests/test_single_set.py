import json
from types import SimpleNamespace

import pytest

from seance import verify
from seance.cases import Case, Result, save_set, set_dir
from seance.programs import last_check
from seance.report import write_reports


def workspace(root):
    source = root / "legacy" / "demo" / "demo.cbl"
    source.parent.mkdir(parents=True)
    source.write_text("demo COBOL", encoding="utf-8")
    python = root / "migrated" / "demo.py"
    python.parent.mkdir()
    python.write_text("# demo Python", encoding="utf-8")
    save_set("demo", "golden-one", Case(stdin=["actual input"]), Result(stdout="stored expected"), "Mainframe one", root)
    meta = set_dir("demo", "golden-one", root) / "set.json"
    info = json.loads(meta.read_text(encoding="utf-8"))
    info["golden"] = True
    meta.write_text(json.dumps(info), encoding="utf-8")
    return source


def test_single_set_uses_saved_mainframe_output_without_changing_report(tmp_path, monkeypatch):
    workspace(tmp_path)
    report, _ = write_reports(verify.Report("demo", "migrated.demo"), tmp_path)
    previous = report.read_bytes()
    monkeypatch.setattr(verify, "load_implementation", lambda _: object())
    monkeypatch.setattr(verify, "get_model", lambda *_: SimpleNamespace(all_files=[]))

    def run(impl, case):
        assert case.stdin == ["actual input"]
        return Result(stdout="wrong Python")

    monkeypatch.setattr(verify, "run_python", run)
    result = verify.verify_saved_set("demo", "migrated.demo", "golden-one", tmp_path)
    assert not result["matched"] and result["reference"] == "Saved mainframe evidence"
    assert "stored expected" in result["diffs"][0]["expected"]
    assert report.read_bytes() == previous


def test_single_set_rejects_stale_or_unknown_evidence(tmp_path):
    source = workspace(tmp_path)
    with pytest.raises(ValueError, match="no longer exists"):
        verify.verify_saved_set("demo", "migrated.demo", "../golden-one", tmp_path)
    source.write_text("changed COBOL", encoding="utf-8")
    with pytest.raises(ValueError, match="different COBOL"):
        verify.verify_saved_set("demo", "migrated.demo", "golden-one", tmp_path)


def test_report_freshness_tracks_added_changed_and_removed_test_data(tmp_path):
    workspace(tmp_path)
    write_reports(verify.Report("demo", "migrated.demo"), tmp_path)
    assert last_check("migrated.demo", tmp_path)["current"]
    save_set("demo", "yours-new", Case(), Result(), "new test", tmp_path)
    status = last_check("migrated.demo", tmp_path)
    assert not status["current"] and status["changed"] == ["Test data"]
    write_reports(verify.Report("demo", "migrated.demo"), tmp_path)
    assert last_check("migrated.demo", tmp_path)["current"]
    (set_dir("demo", "golden-one", tmp_path) / "console.txt").write_text("modified expected output", encoding="utf-8")
    assert last_check("migrated.demo", tmp_path)["changed"] == ["Test data"]
    (set_dir("demo", "yours-new", tmp_path) / "set.json").unlink()
    assert not last_check("migrated.demo", tmp_path)["current"]
