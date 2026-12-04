# Blog draft (Bonus Blog Prize)

Rules: publish it yourself on a third-party blog during the Submission Period (it ends December 4, 2026, 2:00 pm PT), and say it
was written as part of the Kiroween 2026 hackathon. This is a factual skeleton. The parts in brackets are yours: write them from
what you actually did, because only you know it. Every number below was measured on 2026-12-04.

---

# Proving a COBOL migration byte for byte, with Kiro

*Written as part of the Kiroween 2026 hackathon (category: Resurrection).*

[Why COBOL, and why you, in two or three sentences.]

## The problem
A COBOL rewrite that looks right is not evidence. Money programs fail on the details: a half cent rounded the other way, a value
silently truncated to fit its field, a sign in the wrong nibble. An auditor needs proof that anyone can re-run.

## What Séance does
Séance compiles the original program with GnuCOBOL 3.1.2, records what it really does, translates it to Python and runs both on
the same inputs. The compiled COBOL is the judge, byte for byte. When the two differ, Séance names the COBOL field, its PIC
and USAGE, the bytes on both sides and, only when the bytes show it, the cause. On the payroll sample's float port, for
example, it reports OUT-TAX as 3609.93 from the COBOL and 3609.92 from the Python, and calls it rounding, because the
values differ by one cent and the COBOL uses ROUNDED.

## How Kiro shaped it
[In your words: how the spec in `.kiro/specs/seance` set the order of work; which steering rule mattered most; whether the
`verify-migration-on-save` hook fired for you; how you used the MCP tools, especially `run_legacy_program`; what you tried
with the `cobol-migrator` agent. Say plainly what did not work.]

## The numbers, failures included
- 325 of the 366 NIST COBOL-85 programs match GnuCOBOL byte for byte. The 41 that do not are published with their reasons.
- On payroll, the saved tests catch 10 of 12 planted bugs. Generate Missing Tests closes one and shows the other never
  changes the output.
- 456 tests and 156 browser checks pass on Windows.

## What I would do next
[Your list. The repository's own: GLOBAL data across nested programs, a re-checkable certificate, Linux CI.]

Code (MIT): github.com/Foxy9795/seance
