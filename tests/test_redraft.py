from types import SimpleNamespace

import pytest

from seance import redraft
from seance.translate import Unsupported


def workspace(root, monkeypatch):
    source = root / "legacy" / "example" / "example.cbl"
    source.parent.mkdir(parents=True)
    source.write_text("the original COBOL", encoding="utf-8")
    python = root / "migrated" / "example.py"
    python.parent.mkdir()
    python.write_bytes(b"value = 11" + bytes([13, 10]) + b"# keep this edit" + bytes([13, 10]))
    tr = SimpleNamespace(code="value = 12" + chr(10), unsupported=[], statements=1)
    monkeypatch.setattr(redraft, "translate", lambda *_: tr)
    return source, python, tr


def test_preview_is_non_destructive_and_restore_swaps_exact_versions(tmp_path, monkeypatch):
    _, python, tr = workspace(tmp_path, monkeypatch)
    original = python.read_bytes()
    backup = python.with_suffix(".py.bak")
    review = redraft.preview("example", tmp_path, "translate")
    assert not review["unchanged"] and "-# keep this edit" in review["diff"]
    assert python.read_bytes() == original and not backup.exists()
    assert redraft.apply("example", tmp_path, "translate", review["fingerprint"])["changed"]
    assert backup.read_bytes() == original and python.read_bytes() == tr.code.encode()
    review = redraft.preview("example", tmp_path, "restore")
    assert "+# keep this edit" in review["diff"]
    assert redraft.apply("example", tmp_path, "restore", review["fingerprint"])["changed"]
    assert python.read_bytes() == original and backup.read_bytes() == tr.code.encode()


@pytest.mark.parametrize("changed", ["python", "cobol", "generator", "backup"])
def test_a_stale_preview_does_not_modify_either_version(tmp_path, monkeypatch, changed):
    source, python, tr = workspace(tmp_path, monkeypatch)
    backup = python.with_suffix(".py.bak")
    backup.write_bytes(b"value = 10")
    mode = "restore" if changed == "backup" else "translate"
    review = redraft.preview("example", tmp_path, mode)
    if changed == "python":
        python.write_bytes(b"value = 25")
    elif changed == "cobol":
        source.write_bytes(b"changed COBOL")
    elif changed == "generator":
        tr.code = "value = 30"
    else:
        backup.write_bytes(b"value = 40")
    expected = (python.read_bytes(), backup.read_bytes())
    with pytest.raises(redraft.StaleDraft):
        redraft.apply("example", tmp_path, mode, review["fingerprint"])
    assert (python.read_bytes(), backup.read_bytes()) == expected


def test_unsupported_translation_leaves_python_in_place(tmp_path, monkeypatch):
    _, python, _ = workspace(tmp_path, monkeypatch)
    original = python.read_bytes()

    def fail(*_):
        raise Unsupported("not supported")

    monkeypatch.setattr(redraft, "translate", fail)
    with pytest.raises(redraft.DraftError, match="current Python was not changed"):
        redraft.preview("example", tmp_path, "translate")
    assert python.read_bytes() == original and not python.with_suffix(".py.bak").exists()


def test_newline_only_difference_is_not_an_overwrite(tmp_path, monkeypatch):
    _, python, tr = workspace(tmp_path, monkeypatch)
    python.write_bytes(b"value = 12" + bytes([13, 10]))
    before = python.read_bytes()
    review = redraft.preview("example", tmp_path, "translate")
    assert review["unchanged"] and not review["diff"]
    assert not redraft.apply("example", tmp_path, "translate", review["fingerprint"])["changed"]
    assert python.read_bytes() == before and not python.with_suffix(".py.bak").exists()

def test_draft_without_saved_data_is_not_reported_as_matched(tmp_path, monkeypatch):
    _, python, _ = workspace(tmp_path, monkeypatch)
    old = python.read_bytes()
    proposal = redraft.preview("example", tmp_path, "translate")
    result = redraft.check("example", tmp_path, "translate", proposal["fingerprint"])
    assert result["status"] == "no-evidence"
    assert python.read_bytes() == old


def test_draft_and_gaps_do_not_replace_saved_python_or_report(tmp_path):
    from seance.samples import install

    install("payroll", tmp_path)
    target = tmp_path / "migrated" / "payroll.py"
    original = target.read_bytes()
    review = redraft.preview("payroll", tmp_path, "translate")
    result = redraft.check("payroll", tmp_path, "translate", review["fingerprint"])
    assert result["status"] == "matched" and result["compared"] > 0
    backup = target.with_suffix(".py.bak")
    backup.write_text("def main(io): raise ValueError('bad draft')", encoding="utf-8")
    review = redraft.preview("payroll", tmp_path, "restore")
    result = redraft.check("payroll", tmp_path, "restore", review["fingerprint"])
    assert result["status"] == "different" and "bad draft" in str(result["diffs"])
    assert target.read_bytes() == original and not (tmp_path / "build" / "reports").exists()
