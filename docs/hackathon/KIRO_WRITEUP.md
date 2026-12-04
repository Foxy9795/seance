# Kiro write-up (for the Devpost form)
Sentences in square brackets are questions only you can answer. Replace them with what happened in your sessions.
Judges read for specifics. The short list of claims to confirm is at the end.

## What Séance is
Séance migrates COBOL to Python and proves each migration by running the original COBOL (GnuCOBOL) and the Python on
the same inputs and comparing every output byte. Category: Resurrection.

## What it does today
- **A dashboard, not a manual.** Drop programs, copybooks and JCL anywhere on the page (several at once); each program takes
  the copybooks and CALLed programs from the same drop. A missing copybook is reported with a Locate button. After an import
  the page shows programs, copybooks, JCL jobs, SQL blocks and CALL relationships, a five-step wizard (import, analyze,
  translate, verify, export) that names the next action, and a health score.
- **Proof.** Both programs run on edge values, random records and your own data (`seance bigcheck` for a whole file that fits in memory);
  a difference shrinks to the smallest input. A false "Spirit matched" is treated as the worst bug.
- **Evidence beyond the saved tests.** Mutation testing plants bugs in the Python; *Generate missing tests* searches for inputs
  that catch the ones the tests missed, with the real COBOL as judge.
- **Analysis** from the COBOL alone (flow, business rules as Gherkin, data dictionary, lineage, migration waves); embedded SQL,
  CICS and JCL; exported packages that carry their own pytest suite; JUnit output for CI.
- **Every difference explained in COBOL terms.** A restless check names the first differing field, its PIC and USAGE,
  its bytes on both sides, and a cause only when the bytes show it (rounding, sign, truncation, size error, spaces vs
  zeros, packed decimal, encoding), else "Unclassified".
- **Measured against GnuCOBOL**, not against opinion: 325 of the 366 NIST COBOL-85 programs match byte for byte
  (`docs/STRESS_NIST.md`, rerun with GnuCOBOL 3.1.2.0 on 2026-12-04). 456 tests and 156 browser checks pass. Use
  **Try a Demo** or Proof Lab's **Repair Replay** to reproduce a match or compare against a deliberately buggy port.

## How Kiro was used
**IDE, CLI, Web, Crew**: Built in Kiro IDE. The whole project was built in the IDE. The CLI, Web and Crew clients were not used. [Confirm or correct: "IDE only" was filled in from repo evidence, not from the author's memory. Which Kiro clients did you use?]
**Spec-driven development**: `.kiro/specs/seance/` holds `requirements.md` (WHEN/THEN, R1 to R9), `design.md` (pipeline,
verification, gap filling, correctness properties, rejected alternatives) and `tasks.md` (status checked against the
repository). The spec fixed the order of work (analyze, record, generate, verify) and the definition of done before any code was written, so each later change could be checked against a requirement and a task instead of a feeling. Each requirement names its test, which is why the test suite grew with the features. [Confirm or correct: "the spec fixed the order of work" was inferred from the repo, not from the author's memory.]
**Steering**: `product.md` fixes the product principle (the proof is the product), the numeric rules (Decimal only,
never float), the stack and the theme. `cobol-migration.md` tells Kiro how to mirror COBOL storage with `store()`,
that a mismatch means the Python is wrong, and to finish with `verify_migration`. `scripts/check_rules.py` turns the
numeric and theme rules into a check that fails the build (a `float()` in the runtime failed it once, and was fixed).
The rule that a mismatch means the Python is wrong, never the saved test data, changed the most: fixes went into the Python or the translator every time, and fixtures were never edited to make a result pass. [Confirm or correct: that this rule "changed the most" was inferred from the repo, not from the author's memory.]
**Hooks**: `verify-migration-on-save` is configured and enabled in `.kiro/hooks/` to request verification
when a file in `migrated/` is saved. It tells Kiro to fix the Python and never to edit fixtures or the COBOL.
[Confirm or correct: only the hook's configuration was checked. Nobody has confirmed that it ever fired. Say so if it did not.]
A second hook, `reverify-after-task` (`.kiro/hooks/reverify-after-task.json`), was made with Kiro's own hook tool in the final
pass: after a spec task is completed it asks Kiro to re-check every program and report the restless ones with their explained
difference. It has not been seen firing.
**MCP**: `seance/mcp_server.py` exposes 14 tools (stdio, HTTP, and inside the app). `run_legacy_program` is the key one: Kiro
asks the real COBOL what it does for any input instead of guessing from the source. `fill_test_gaps` lets Kiro close test
gaps itself. Read-only tools are auto-approved; tools that write files are not. The settings are written for nine agents,
with a portable form that names no folder of the machine.
**Property-based testing**: Hypothesis generates valid records from the copybook layout, runs the compiled COBOL and
the Python, and the first difference is shrunk to a small input. On the `loan` and `payroll` sample programs:
- The naive `loan` port shrinks to one record of zeros: the COBOL finishes normally, the Python raises
  `ZeroDivisionError` (float division).
- The naive `payroll` port shrinks to a single record. In a run from a fresh clone on 2026-12-04 it shrank to the input
  `012799998` (hours and rate): the COBOL wrote OUT-TAX 3609.93 and the float port 3609.92, which Séance explains as
  Rounding (one cent, and the COBOL uses ROUNDED). The shrunk record depends on the random search, so another run can
  find a different one. [Confirm this example is approved for the public description. An earlier draft quoted 40149.20
  vs 40149.19; that run was not reproduced in the final pass.]
**Beyond the saved tests**: mutation testing plants bugs in the Python. On `payroll` (re-measured on 2026-12-04), the saved
tests caught 10 of 12. Gap filling closed one (the constant 1500 changed to 1501 on COBOL line 45, caught by a new saved set
the COBOL confirms) and showed the other (`<=` changed to `<` on COBOL line 43) never changes the output: tested at its edge
on 4 inputs. It reports that as
"likely equivalent", with the number of edge hits behind the claim, not as a pass.
**Review loop**: a second AI agent (Antigravity) reviewed each release independently and produced written findings
(`docs/review/`). Each finding was reproduced on GnuCOBOL before it was fixed in Kiro, and each fix became a test or a probe
program, so the same bug cannot come back. It made the written finding plus a reproducing probe the unit of work: Kiro is asked to fix one reproduced finding at a time, and it is done only when the probe passes on both sides. [Confirm or correct: how the review loop changed the way findings were handled was inferred from the repo, not from the author's memory. Do you want to name Antigravity?]
**Custom agents**: `cobol-migrator` (`.kiro/agents/cobol-migrator.md`), written in the final pass from the kiro.dev
configuration reference. It loads both steering files and the Séance MCP server, may write only in `migrated/`, is denied
`legacy/` and `fixtures/`, and loops describe, draft, verify, read the explained difference, fix, until "Spirit matched".
Not verified in Kiro: `docs/hackathon/KIRO_RUN.md` is the script for a real run. **Powers and Kiro Crew**: not used.
**Spec-driven final pass**: the two features of the last pass were specified first, in `.kiro/specs/explain-difference/`
and `.kiro/specs/kiro-depth/` (requirements in WHEN/THEN form, design, tasks ticked against the repository).

## What was not written here
The three course programs in `samples/` are CC-BY-4.0 and unchanged (see `THIRD_PARTY.md`). GnuCOBOL and the NIST suite are
downloaded when used, not stored in the repository.

## Claims the owner must confirm before publishing
1. Which Kiro clients you used (the text says IDE only).
2. That the spec fixed the order of work.
3. That "a mismatch means the Python is wrong" changed your output the most.
4. Whether `verify-migration-on-save` ever fired in your sessions.
5. That the payroll example may be published (and which one).
6. How the second review changed your workflow, and whether to name Antigravity.
7. Whether the `cobol-migrator` agent and the `reverify-after-task` hook work in your Kiro (`docs/hackathon/KIRO_RUN.md`).
