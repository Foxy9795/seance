"""A verification receipt stays tied to the inputs that actually ran."""
import pytest

from seance import verify
from seance.report import check_inputs, to_dict
from seance.samples import install


def test_receipt_does_not_rehash_files_that_changed_after_check(tmp_path):
    install("loan", tmp_path)
    impl = "migrated.loan"
    inputs = check_inputs("loan", impl, tmp_path)
    report = verify.Report("loan", impl, checked_inputs=inputs)
    (tmp_path / "migrated" / "loan.py").write_bytes(b"# newer version")
    assert check_inputs("loan", impl, tmp_path)["python_sha256"] != inputs["python_sha256"]
    body = to_dict(report, tmp_path)
    assert body["receipt"]["python_sha256"] == inputs["python_sha256"]
    assert "checked_inputs" not in body


def test_check_aborts_if_files_change_mid_run(tmp_path, monkeypatch):
    install("loan", tmp_path)
    monkeypatch.setattr(verify, "ROOT", tmp_path)
    monkeypatch.setattr(verify, "load_implementation", lambda _: object())
    monkeypatch.setattr(verify, "get_model", lambda _: object())
    monkeypatch.setattr(verify, "replay_sets", lambda *a, **k: ([{"differing": 0}], []))

    def change(*_):
        (tmp_path / "migrated" / "loan.py").write_bytes(b"# version written during check")
        return 1, None, None

    monkeypatch.setattr(verify, "random_check", change)
    with pytest.raises(ValueError, match="changed during the check"):
        verify.verify("loan")
