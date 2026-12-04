# Séance 1.3.0

**Others translate COBOL. Séance proves it.** Séance compiles your COBOL with GnuCOBOL 3.1.2, translates it to Python, runs
both on the same inputs and compares every output byte.

## New in 1.3.0
- **Every difference explained in COBOL terms.** A "Spirit restless" check now names the first differing field, its PIC and
  USAGE, its byte offset, the bytes on both sides and both decoded values. It names a cause only when the bytes show one:
  rounding, sign, truncation, size error or overflow, spaces vs zeros, packed-decimal decode or encoding; otherwise
  "Unclassified". The same explanation is in the Check tab, the reports, Repair Replay and the `verify_migration` MCP result.
- **Kiro:** a `cobol-migrator` custom agent (`.kiro/agents/`) that cannot write to the COBOL or the saved COBOL answers, and a
  second hook that re-checks every program after a spec task. Neither has been seen running in Kiro yet.
- **Nothing leaves your computer.** The optional OpenAI and Claude review was removed. A test blocks the network and runs the app.
- **Safer by default.** COBOL that calls `SYSTEM` or a routine that changes files is refused before it is compiled
  (`SEANCE_ALLOW_SYSTEM_CALLS=1` for source you trust).
- **Checked in the browser:** 156 checks drive the page in Edge, with axe-core, text contrast on both results, keyboard-only
  Repair Replay and Check, reduced motion, and three window widths. They also run in CI.
- From 1.2.14 to 1.2.20: Proof Lab, Repair Replay, the live loan and payroll demos, translation preview, saved minimised
  failures, workspace handoff and more. See `CHANGELOG.md`.

## Measured (Windows, GnuCOBOL 3.1.2.0, 2026-12-04)
- 325 of the 366 NIST COBOL-85 programs match byte for byte. The 41 that do not are in `docs/STRESS_NIST.md`.
- 456 tests pass. 156 browser checks pass. `scripts/check_rules.py` passes, with one warning: six questions in the Kiro
  write-up still wait for the author.

## Install (Windows, Python 3.12 or newer)
Unzip, open PowerShell in the folder, then:
```powershell
python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -e .; .\.venv\Scripts\seance setup
.\.venv\Scripts\seance serve
```
Then click **Proof Lab**, **Try Repair Replay**, **Run 3 known cases**.

Check the download: the SHA-256 of `seance-1.3.0.zip` is in `seance-1.3.0.zip.sha256`, next to it on this release page.

## Limits
GnuCOBOL is the judge, not your mainframe's compiler. A match means the Python agrees with GnuCOBOL 3.1.2 on the inputs that
were run. Windows only in CI. See README, Limits, for the full list.
