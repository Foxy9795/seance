"""Demo loading uses shipped assets but cannot clobber a user's workspace."""
import pytest

from seance import samples
from seance.programs import ProgramError


@pytest.mark.parametrize("relative", ["legacy/loan/loan.cbl", "migrated/loan.py", "fixtures/loan/keep.txt"])
def test_demo_refuses_to_replace_existing_workspace_files(tmp_path, relative):
    path = tmp_path / relative
    path.parent.mkdir(parents=True)
    path.write_bytes(b"existing workspace content")
    with pytest.raises(ProgramError, match="No demo files were copied"):
        samples.install("loan", tmp_path)
    assert path.read_bytes() == b"existing workspace content"
    assert set(p for p in tmp_path.rglob("*") if p.is_file()) == {path}


def test_demo_can_be_reopened_without_resetting_edited_python(tmp_path):
    assert samples.install("loan", tmp_path)["added"] == ["loan"]
    path = tmp_path / "migrated" / "loan.py"
    assert path.is_file()
    assert (tmp_path / "migrated" / "loan_naive.py").is_file()
    path.write_bytes(b"# my changes\n")
    assert samples.install("loan", tmp_path)["already"] == ["loan"]
    assert path.read_bytes() == b"# my changes\n"
