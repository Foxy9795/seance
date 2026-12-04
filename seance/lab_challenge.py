"""Run curated counterexamples against shipped code only, outside the user's workspace."""
from __future__ import annotations

import hashlib
import runpy
import shutil
import tempfile
from pathlib import Path
from types import SimpleNamespace

from .cases import run_cobol, run_python
from .recorder import ROOT, LegacyRuntimeError, cobc_available, compile_legacy, get_model
from .explain import explain
from .scenario import typed_case

CASES = [
    ("Control", "A zero-rate loan with an exact division.", "CONTROL ", 120000, 0, 12),
    ("Rounding", "A half-cent payment tests the rounding rule.", "ROUNDING", 3, 0, 2),
    ("Zero term", "An invalid loan tests the legacy error path.", "ZEROTERM", 120000, 0, 0),
]


def scenario(cents: int, rate: int, months: int) -> dict:
    if not (0 <= cents <= 999_999_999 and 0 <= rate <= 99_999 and 0 <= months <= 999):
        raise ValueError("Loan scenario is outside the bundled program's field sizes.")
    return run([("Your scenario", f"{cents // 100:,}.{cents % 100:02d} principal; "
                  f"{rate // 100}.{rate % 100:02d}% annual rate; {months} months.",
                  "CUSTOM  ", cents, rate, months)])


def run(cases=None, *, trusted_candidate: str | None = None) -> dict:
    cases = CASES if cases is None else cases
    if not cobc_available():
        raise LegacyRuntimeError("Install GnuCOBOL to run the live loan challenge. Format conversions do not need it.")
    source = ROOT / "samples" / "loan"
    rows = []
    with tempfile.TemporaryDirectory(prefix="seance_challenge_") as work:
        root = Path(work)
        shutil.copytree(source / "legacy", root / "legacy" / "loan")
        model = get_model("loan", root)
        exe = compile_legacy("loan", root)
        out_file = next((f for f in model.all_files if f.assign == "OUTPUT.DAT"), None)
        selected = source / "migrated.py"
        if trusted_candidate is not None:
            # The only caller is Repair Replay, which derives this from bundled source and fixed flags.
            selected = root / "candidate.py"
            selected.write_text(trusted_candidate, encoding="utf-8", newline="\n")
        versions = [SimpleNamespace(**runpy.run_path(str(path))) for path in (source / "naive.py", selected)]
        for label, explanation, loan_id, cents, rate, months in cases:
            record = f"{loan_id}{cents:09d}{rate:05d}{months:03d}"
            case = typed_case(model, {"INPUT.DAT": [record]}, [])
            original = run_cobol(exe, model, case, timeout=10)
            cobol = _output(original)
            if not cobol["record"] or cobol["return_code"] or cobol["error"]:
                raise LegacyRuntimeError("The shipped COBOL did not produce its expected output. No score was recorded.")
            attempts = []
            for variant in versions:
                attempt = _output(run_python(variant, case, limit=5))
                matched = bool(attempt["record"] == cobol["record"] and attempt["return_code"] == cobol["return_code"]
                               and not attempt["error"] and attempt["console"] == cobol["console"])
                why = None
                if not matched and out_file is not None and attempt["record"] and attempt["record"] != cobol["record"]:
                    why = explain(out_file.record, cobol["record"].rstrip("\n").encode("latin-1"), attempt["record"].rstrip("\n").encode("latin-1"), model.path)
                attempts.append({**attempt, "matched": matched, "explain": why})
            rows.append({"label": label, "explanation": explanation, "input": record, "cobol": cobol,
                         "first_draft": attempts[0], "checked_port": attempts[1]})
    return {"scope": (f"{len(rows)} test record{'s' if len(rows) != 1 else ''}; CRLF normalized to LF. "
                      "No request was sent to an AI provider."),
            "rows": rows, "source_hashes": {
                path.relative_to(source).as_posix(): hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
                for path in (source / "legacy" / "loan.cbl", source / "legacy" / "INREC.cpy",
                             source / "legacy" / "OUTREC.cpy", source / "naive.py", source / "migrated.py")
            }}


def _output(result) -> dict:
    output = result.outputs.get("OUTPUT.DAT", b"").replace(b"\r\n", b"\n")
    return {"record": output.decode("ascii") if output else "", "return_code": result.return_code,
            "error": result.error, "console": result.stdout}
