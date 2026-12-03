"""An executable repair exercise for the bundled loan, never user-supplied code."""
from __future__ import annotations

from hashlib import sha256
from random import Random

from .lab_challenge import run
from .recorder import ROOT, LegacyRuntimeError

SUITE_VERSION = "loan-repair-1"


def _edit(text, old, new, expected):
    if text.count(old) != expected:
        raise LegacyRuntimeError("The bundled repair exercise no longer matches its source. No score was recorded.")
    return text.replace(old, new)


def _candidate(rounding: bool, status: bool):
    original = (ROOT / "samples" / "loan" / "migrated.py").read_text(encoding="utf-8")
    updated = original
    if not rounding:
        # The two WS-PAY computation targets have the same explicit rounding flag and guarded mode.
        updated = _edit(updated, ", True)], guarded=True):", ", False)], guarded=True):", 2)
    if not status:
        updated = _edit(updated, """S.move('E', "OUT-STATUS")""", """S.move('K', "OUT-STATUS")""", 2)
    return updated


def generated_cases(seed: int) -> list:
    rng = Random(seed)
    rows = []
    for i in range(16):
        mix = i % 4
        if mix == 0:
            cents, rate, months = rng.randrange(1, 100_000, 2), 0, 2
            category, purpose = "Half-cent", "An odd cent amount divided by two exercises rounding."
        elif mix == 1:
            cents, rate, months = rng.randrange(100, 100_000_000), rng.choice((0, 125, 525)), 0
            category, purpose = "Zero term", "Verify the error record on a different loan."
        elif mix == 2:
            months = rng.randrange(2, 36)
            cents, rate = months * rng.randrange(1, 50_000), 0
            category, purpose = "Exact", "Check that the repairs did not change an exact payment."
        else:
            cents, rate, months = rng.randrange(10_000, 100_000_000), rng.randrange(1, 3001), rng.randrange(1, 361)
            category, purpose = "Interest", "Exercise a loan with nonzero annual interest."
        rows.append((f"{category} {i // 4 + 1}", purpose, f"SEED{i:04d}", cents, rate, months))
    return rows


def replay(rounding: bool, status: bool, seed: int | None):
    candidate = _candidate(rounding, status)
    cases = generated_cases(seed) if seed is not None else None
    evidence = run(cases, trusted_candidate=candidate)
    rows = [{"label": r["label"], "explanation": r["explanation"], "input": r["input"],
             "cobol": r["cobol"], "candidate": r["checked_port"]} for r in evidence["rows"]]
    return {
        "schema": "seance.repair-replay.v1", "suite_version": SUITE_VERSION, "seed": seed,
        "rounding": rounding, "error_status": status, "rows": rows,
        "matches": sum(row["candidate"]["matched"] for row in rows),
        "candidate_sha256": sha256(candidate.encode("utf-8")).hexdigest(),
        "reference_sha256": {k: v for k, v in evidence["source_hashes"].items() if k.startswith("legacy/")},
        "scope": "Only the shown fictional records were checked. No workspace changes or AI calls.",
        "rules": [{"label": "Round the payment to cents", "enabled": rounding,
                   "before": "Payment calculation: rounding off", "after": "Payment calculation: rounding on",
                   "cobol_lines": [37, 41]},
                  {"label": "Return the legacy error status", "enabled": status,
                   "before": "On arithmetic error: status K", "after": "On arithmetic error: status E",
                   "cobol_lines": [38, 43]}],
    }
