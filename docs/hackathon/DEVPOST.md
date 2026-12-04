# Devpost form text (Séance, Kiroween 2026)

Copy each block into the field of the same name. Text in square brackets is for you to fill in or confirm; do not paste the
brackets. Every number here was measured on Windows with GnuCOBOL 3.1.2.0 on 2026-12-04 (see `docs/FINAL_PASS_LOG.md`).

## Project name
Séance

## Elevator pitch
Others translate COBOL. Séance proves it: it runs the real COBOL beside its Python translation, compares every output byte,
and explains each difference in COBOL terms.

## Category
Resurrection

## Built with
python, fastapi, uvicorn, hypothesis, pytest, gnucobol, cobol, javascript, html, playwright, mcp, kiro

## Try it out (links)
- Repository: https://github.com/Foxy9795/seance
- Test build: https://github.com/Foxy9795/seance/releases/tag/v1.3.0 (after you publish the release, see the hand-off in `docs/FINAL_PASS_REPORT.md`)

## Demo video
[Your public YouTube URL. Unlisted is rejected.]

## Working demo URL
https://github.com/Foxy9795/seance/releases/tag/v1.3.0 . There is no hosted app on purpose: Séance compiles and runs the COBOL
it is given, with the rights of the person running it, so it must run on the judge's own machine.

## Testing instructions (private)
Windows, Python 3.12 or newer, about 700 MB of disk. No account or key.
```powershell
git clone https://github.com/Foxy9795/seance; cd seance
python -m venv .venv; .\.venv\Scripts\python.exe -m pip install -e .; .\.venv\Scripts\seance setup
.\.venv\Scripts\seance serve
```
`seance setup` downloads GnuCOBOL 3.1.2 (86 MB, SHA-256 checked). In a fresh clone on 2026-12-04 the whole setup took 156 s.
The 60-second demo: click **Proof Lab** (top bar), **Try Repair Replay**, **Run 3 known cases** (1 of 3 match), tick
**Round the payment to cents** and run (2 of 3), tick **Return the legacy error status** and run (3 of 3), then
**Run 16 fresh cases**. A real workspace: `.\.venv\Scripts\seance samples load loan`, open LOAN, pick the float port
`migrated.loan_naive` and click **Run Check**: Spirit restless, with the field and the cause under each difference.
Tests: `.\.venv\Scripts\python.exe -m pytest -q` (456 tests, about 4 minutes).

## Technology requirement: how Kiro is used
- **Specs** (`.kiro/specs/`): `seance/` (requirements R1 to R9 in WHEN/THEN form, design, tasks checked against the repository)
  set the order of work and the definition of done. The final pass specified its two features first:
  `explain-difference/` and `kiro-depth/`.
- **Steering** (`.kiro/steering/`): `product.md` (the proof is the product, money in `Decimal`, never `float`, the stack and
  theme) and `cobol-migration.md` (mirror COBOL storage, a mismatch means the Python is wrong, finish with `verify_migration`).
  `scripts/check_rules.py` turns these rules into a check that fails the build.
- **Hooks** (`.kiro/hooks/`): `verify-migration-on-save` re-verifies a program when its Python is saved;
  `reverify-after-task` re-checks every program after a spec task is completed. [Confirm whether you saw them fire.]
- **Custom agent** (`.kiro/agents/cobol-migrator.md`): migrates one program in a loop until the COBOL says "Spirit matched";
  it may write only Python and is denied the COBOL and the saved COBOL answers. [Not verified in Kiro yet; see `KIRO_RUN.md`.]
- **MCP** (`.kiro/settings/mcp.json`, `seance/mcp_server.py`): 14 tools, including `run_legacy_program` (Kiro asks the real
  COBOL what it does) and `verify_migration` (which now returns the explained difference). Only the 7 tools that read are
  approved in advance.
- **Property-based testing**: Hypothesis generates valid records from the copybook layout, runs both programs and shrinks the
  first difference to a small input.
- Not used: Kiro Powers, Kiro Crew.

## Description

### Inspiration
[One or two sentences in your own words.] COBOL still runs payroll, loans and benefits. Rewrites fail less because the new code
is hard to write than because nobody can show it behaves exactly like the old: the same rounding, truncation and signs on
every record.

### What it does
Drop COBOL programs, copybooks or a JCL job. Séance compiles them with GnuCOBOL, records what the real program does on edge
cases and random records, translates it to Python statement by statement, and checks the Python against the COBOL byte for
byte. When they differ ("Spirit restless") it names the COBOL field, its PIC and USAGE, the bytes on both sides and, only when
the bytes show it, the cause: rounding, sign, truncation, size error or overflow, spaces vs zeros, packed decimal or encoding.
Mutation testing then plants small bugs in the Python to show when the saved tests are too weak, and Generate Missing Tests
asks the real COBOL for the answers that close the gap. Repair Replay lets anyone feel this in a minute.

### Proof, with the failures published
- 325 of the 366 NIST COBOL-85 test programs match GnuCOBOL byte for byte. The 41 that do not are listed with their reasons in
  `docs/STRESS_NIST.md` (Report Writer, for one, is not supported: 0 of 4).
- 456 tests and 156 browser checks pass (axe-core, AA contrast on both results, keyboard-only use, three widths). CI runs both on Windows.
- On the payroll sample, the saved tests catch 10 of 12 planted bugs; Generate Missing Tests closes one more and shows the last
  one never changes the output.
- The app makes no outbound connection; a test blocks the network and runs it. COBOL that calls `SYSTEM` is refused.

### How we built it with Kiro
[Paste "How Kiro was used" from `KIRO_WRITEUP.md` after answering its bracketed questions.]

### Challenges
Matching GnuCOBOL exactly: ROUNDED is round-half-away-from-zero, a store without ROUNDED truncates, and a value too wide for
its field loses its high-order digits silently. Every such rule is a test against the compiled COBOL, never against a guess.
[Add what was hardest for you.]

### What's next
GLOBAL data shared between nested programs (four NIST programs fail on it), a hash-linked certificate that anyone can re-check,
Linux CI, and a replay site that shows recorded results without installing anything.

### Limits
GnuCOBOL is the judge, not your mainframe's compiler: a match means agreement with GnuCOBOL 3.1.2 on the inputs that were
run. Windows only in CI. Not supported: Report Writer, SCREEN SECTION, IMS, POINTER, and the others listed in the README.

## Bonus fields
Leave blank unless true: Startup, Student, Ghost of Kiroween Past, Kiro Crew app. Blog and Social Blitz: paste the URLs only
after you publish them (drafts in `BLOG_DRAFT.md` and `SOCIAL_DRAFT.md`).
