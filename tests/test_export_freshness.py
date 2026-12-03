"""The exported Python never borrows an older check's verdict."""
import hashlib
import io
import json
import zipfile

import pytest

from seance.export import bundle
from seance.report import _evidence, source_sha
from seance.samples import install


@pytest.mark.parametrize("edit", [None, "python", "data"])
def test_export_only_includes_current_report(tmp_path, edit):
    install("payroll", tmp_path)
    name = "payroll"
    src = tmp_path / "migrated" / "payroll.py"
    p = tmp_path / "build" / "reports" / "migrated_payroll.json"
    p.parent.mkdir(parents=True)
    p.write_text(json.dumps({"program": name, "verdict": "Spirit matched", "matched": True,
                             "saved_only": True, "receipt": {"cobol_sha256": source_sha(name, tmp_path),
                                "evidence_sha256": _evidence(name, tmp_path),
                                "python_sha256": hashlib.sha256(src.read_bytes()).hexdigest()[:16]}}), encoding="utf-8")
    p.with_suffix(".md").write_text("Spirit matched", encoding="utf-8")
    if edit == "python":
        src.write_bytes(src.read_bytes() + b"# changed")
    if edit == "data":
        (tmp_path / "fixtures" / name / "extra.txt").write_text("changed", encoding="utf-8")
    _, raw = bundle(name, root=tmp_path)
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        readme = z.read("payroll_python/README.md").decode()
        assert ("payroll_python/REPORT.md" in z.namelist()) is (edit is None)
        assert ("Spirit matched" in readme) is (edit is None)
        assert ("not current" in readme) is (edit is not None)
