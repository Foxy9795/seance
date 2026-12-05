# Changelog

All notable changes to Séance. The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the
version numbers follow [Semantic Versioning](https://semver.org/).

## [Unreleased]
### Added
- `scripts/polish_demo.py` edits a take from `record_demo.py`: close-ups of the results, the silent waits while a check
  runs cut out, the audio at -14 LUFS, and the captions moved to the new times. Nothing is added to the screen.

## [Unreleased]

### Fixed
- Menu-driven programs (for example one that loops until you choose "00. Exit") can be imported. The generated console input now ends with the exit choice read from the program's own DISPLAY menu, so the real COBOL finishes instead of timing out. The timeout message says what to do when the exit choice is not found.

## [1.3.1]

### Fixed
- Fresh installs: `opentelemetry-api` is capped below 1.46, because FastAPI 0.165 calls a logs API that 1.46 changed. Without the cap, every request in the test client failed (61 tests). `pyproject.toml` and `requirements.txt` carry the same cap.
- No feature changes since 1.3.0.

## [1.3.0] - 2026-12-04
Headline: Others translate COBOL. Séance proves it.
### Added
- Every difference explained in COBOL terms (`seance/explain.py`, spec in `.kiro/specs/explain-difference`): the first
  differing field of a record with its PIC, USAGE, offset, both byte strings and both values, and a cause only on evidence
  (Rounding, Sign, Spaces vs zeros, Packed-decimal decode, Truncation, Size error or overflow, Encoding, else Unclassified).
  It is in the Check tab, the JSON and Markdown reports, the `verify_migration` MCP result and Repair Replay.
- Kiro: the `cobol-migrator` custom agent (`.kiro/agents/cobol-migrator.md`), the `reverify-after-task` hook, and
  `docs/hackathon/KIRO_RUN.md` for a real run (spec in `.kiro/specs/kiro-depth`). Not yet seen running in Kiro.
- `tests/test_offline.py`: the app's main routes and Repair Replay run with every non-loopback connection blocked.
- ui_check: no sideways scrolling at 1920, 1366 and 1024 px, reduced motion, keyboard-only Repair Replay and Check, AA
  contrast on both the restless and the matched result. 156 checks in all.
- `docs/DECISIONS.md`, `docs/FINAL_PASS_LOG.md`, `docs/RELEASE_NOTES.md`.
### Removed
- The optional OpenAI and Claude review in Proof Lab (added in 1.2.17). Its confirmation showed the source and the
  converted artifact but not the instructions and model setting that were also sent, and nothing proved the rest of the app
  stays offline. The app now makes no outbound connection, and a test blocks the network and runs it (`tests/test_offline.py`).
### Security
- COBOL that CALLs `SYSTEM`, or a routine that changes files or folders (`CBL_DELETE_FILE`, `C$COPY` and the like; the list is
  `RISKY_CALLS` in `seance/recorder.py`, taken from `cobc --list-system`), is refused before it is compiled or run. It ran the
  command on the computer with the user's rights before. `SEANCE_ALLOW_SYSTEM_CALLS=1` allows it for source you trust. A call
  through a data name (`CALL WS-NAME`) cannot be seen in advance; the README Limits say so.
### Fixed
- The Settings page showed nothing after a visit to Docs, AI Agent or Activity and back (it moved two nodes out of the settings
  dialog, and the next page destroyed them).
- `scripts/ui_check.py` and `scripts/record_demo.py` could not find the bundled GnuCOBOL from their throwaway copy of the project,
  so on a clone set up by the Quick Start every program drop failed with "cobc not found".
- Accessibility (axe-core 4.14.1): 10 settings controls without a name, `aria-pressed` on tabs, the status line hiding the verdict
  from screen readers, labels that did not start with their visible text, nested lists, an empty table header, skipped headings.
- README, CONTRIBUTING, the checklist and `seance doctor` named `scripts/audit_ui.py`, deleted in 1.2.8, and wrong test and check counts.
### Added
- Tests for the new guard; checks in `ui_check.py` for settings controls, headings, the SYSTEM refusal, axe-core on
  12 pages (when axe-playwright-python is installed), and text contrast (4.5:1, 3:1 for large text) on 12 pages.
- `check_rules.py` fails when README, CONTRIBUTING or `docs/` name a script or file that does not exist.
- A `browser` job in CI that runs `ui_check.py`. It passed on GitHub's Windows runner, so it now fails the build when it fails.
- The glossary and the README Limits say that GnuCOBOL, not the mainframe's compiler, is the judge.
### Changed
- `axe-playwright-python` joins the `dev` extra (development only).
- `docs/COMPARISON.md` states the limits of the comparison table.

## [1.2.20]

- Proof Lab, Repair Replay and the COBOL workspace now share one interface, server and navigation.

## [1.2.19]

- Repair Replay lets judges find two deliberately planted mistakes and apply each repair independently.
- Run 16 fresh, seeded cases against real COBOL and download a receipt for the exact candidate and run.

## [1.2.18]

- Compare existing or edited artifacts side by side with exact field-level evidence and redacted receipts.
- Run your own bounded loan scenario through real COBOL and both shipped Python ports.

## [1.2.17]

- Added Proof Lab and a live COBOL-versus-Python loan challenge with downloadable evidence.
- Added checked JSON, YAML and portable TOML conversions and a structural Kubernetes-to-Compose conversion.
- Added optional, explicitly confirmed OpenAI and Claude reviews that cannot modify or execute code.

## [1.2.16]

- A workbench shows the next migration step and remembers recently opened programs and tabs.
- Try Input separates scratch work from saved replay. Run your own input and keep it as a named test with expected results recorded from the real COBOL.
- Saved test data can be searched, filtered by source, and sorted. Multiple uploads keep the selected destination and encoding.
- Download a workspace handoff with verification status, evidence counts, and next steps, without including source or input files.
- Refreshed slate-and-amber colors, clearer hierarchy, and larger default interface and code text.

## [1.2.15]

- Test a proposed translation or backup against saved evidence before changing the current Python.
- Verify that the files stayed unchanged during a check and tie the receipt to the inputs actually checked.
- Standalone exports no longer present an out-of-date verification report as proof for the exported code.

## [1.2.14]

### Added
- Open a live loan or payroll demo from the app with both a matching Python port and a deliberately buggy one.
- Preview a fresh translation before applying it, including lines changed and statements still unsupported.
- Preview and restore the previous Python backup. Replacements are rejected if the saved files changed after preview.
- Verify one set from Test Data against its stored COBOL or mainframe output, without replacing the latest program-wide check.
- Mark a check out of date when its saved evidence, COBOL, or Python changes.
- Save a minimized random failure as a repeatable test with exact inputs and expected output recorded from the real COBOL.
- Run saved tests without generating random input; the scope is shown in reports and check history.
- A dashboard review panel jumps directly to programs that need another look, have not been checked, or currently match.
- Pin programs in their action menu to keep them first in the list and sidebar. Pins stay in the browser.
- Search and filter saved-run and random-run differences in the Check tab.

### Fixed
- The keyboard skip link preserves the active program and tab; the differences list can be scrolled from the keyboard.
- Demo loading checks for collisions before copying any files.
- Convert unsigned decimal DISPLAY fields with BLANK WHEN ZERO using GnuCOBOL's actual storage width, formatting and numeric moves. Preserve the offsets of following fields.
- Reject plain BLANK WHEN ZERO pictures with P scaling instead of generating code with an unverified layout.
- Verification no longer counts unclassified crashes or different exit codes as equivalent failures.
- Bigcheck distinguishes a missing output file from an empty one.

## [1.2.13]

### Fixed
- README: removed the description of the old in-app guide, tour and sample picker; it now describes the tutorial and the `samples load` command.
- Test: the bare-command test forces UTF-8 output, so it passes on Windows consoles that use cp1252.

### Changed
- The demo recorder makes a narrated 1920x1080 MP4 (neural voice, needs internet).

## [1.2.12]

### Changed
- Removed dead code: the old guide/tour/sample picker in the page and unused Python helpers.

### Added
- `scripts/record_demo.py` records a captioned demo video (under 3 minutes) on a throwaway copy.

## [1.2.11] - 2026-11-22
The last items of the second audit, each measured on GnuCOBOL 3.1.2 and kept as a program in `tests/probes/`.
### Fixed
- FILE STATUS corners: OPEN EXTEND of a missing indexed file that is not OPTIONAL is 35 (not 05); a WRITE to an indexed or relative file opened I-O with sequential access is 48; DELETE FILE of a file that is not there is 35; a WRITE of a record shorter than the smallest RECORD VARYING allows is 44 (a longer one is cut, status 00).
- A short record read from a variable-length sequential file leaves the rest of the record area as it was (a LINE SEQUENTIAL record is still padded with spaces, which is what GnuCOBOL does).
- `FUNCTION LENGTH` and `LENGTH OF` of a group that holds an OCCURS DEPENDING ON table follow the DEPENDING ON item, and `FUNCTION LENGTH` of it prints as a function result does.
- A program with an OCCURS DEPENDING ON table that has an entry after it, or another such table inside it, is refused with a message, as GnuCOBOL refuses it.
### Still open (also in the README, under Limits)
- GLOBAL data and files shared between the programs of one source file (4 NIST programs); `BLANK WHEN ZERO` on a field with `V` (GnuCOBOL gives it an extra byte and digit: a compiler quirk, not copied); several record descriptions on one indexed file; `bigcheck` for a file larger than memory; the commands use the workspace of the folder Séance is installed in.
## [1.2.10] - 2026-11-22
### Changed (the page)
- Lighter dashboard: smaller cards, one line of progress (translated, verified, coverage, missing copybooks) instead of a second row of cards and a funnel, less motion. The health ring no longer has a seam at the top.
- A step that failed shows a red cross (unreadable program, statements the translator left, a Python that differs), not a green check.
- Each program in the list has a three-dot menu: Open, Run check, Show the Code, Show the Analysis, Add test data, Export Python file, Delete.
### Fixed (second audit of 1.2.6)
- COMP-3 with an even number of digits no longer reads its padding nibble as a digit (42 was read as 142). An unsigned COMP-5 takes the magnitude of a negative result. A COMP-1 or COMP-2 that overflows is a size error and no longer crashes; INF moved to a fixed-point field gives zero. A negative literal with an exponent (`-1.5E+05`) translates.
- CALL: the called program starts with the caller's RETURN-CODE and the caller's is left alone when it does not set it; a linkage item longer than the argument writes back into the caller's bytes. After a GO TO that leaves a PERFORM, running off the end of the program ends the run instead of returning to the PERFORM. The AFTER variables of PERFORM VARYING go back to their FROM value each time the outer one steps.
- EVALUATE `WHEN > 10 AND < 20`; SEARCH ... VARYING follows the index; INSPECT CONVERTING / REPLACING with ZEROES; `FUNCTION SUBSTITUTE` with an empty pattern.
- `run.py` of an exported package reads standard input only when the program ACCEPTs (it hung in a pipe); `check-all --only` says when nothing matched; `--junit` creates its folder; a POST with no body is not refused for its content type.
- Every one of these is a program in `tests/probes/` run on GnuCOBOL and on the Python.
### Not done
- `BLANK WHEN ZERO` on a field with V (F-MATH-07); OCCURS DEPENDING ON group length (F-ODO-01/02/03); GLOBAL items in nested programs (F-FLW-06/07); FILE STATUS 48, 44 and 35 corner cases and the short-record buffer tail (F-FIL-07..11); `bigcheck` on files that do not fit in memory (F-BGC-03/04); `check-all` ignoring the working directory (F-CLI-02).
- Not reproduced: F-EXP-02 (called programs are in the exported module).
## [1.2.9] - 2026-11-22
### Changed (the page)
- The empty dashboard is a hero with an animated diagram (COBOL, Séance, Python, "Spirit matched"), one large import box with the accepted types, and five step cards. The wall of feature cards (and its locks) is gone from the dashboard; the features are documentation, on the Documentation page.
- After an import the dashboard shows an "Import complete" summary and the import statistics: programs, copybooks, JCL jobs, SQL blocks and CALL relationships, then translated, verified, coverage and missing copybooks. Numbers count up; cards, bars and the health ring animate in (off with Settings > Animation: Reduce, or the system setting).
- Settings is a page of its own (`#/settings`) with a Help section: the tutorial, documentation, AI agent setup, shortcuts, about. The tutorial (five illustrated steps) opens by itself the first time only and afterwards only from there.
- "What is Séance?" is a labelled button in the top bar (hover, focus or click).
- Search (Ctrl+K) also finds the tutorial, documentation, AI agent setup, the activity log and every feature, with or without programs.
- `seance/programs.py` reports `sql_blocks` and `call_count` for each program.
## [1.2.8] - 2026-11-22
Fixes from the review of 1.2.6, then a pass over the whole product.
### Fixed
- SEARCH ALL is a binary search as libcob does it (`head`, `tail`, `(head + tail) / 2`), over the keys in the order the table declares them, ASCENDING or DESCENDING, and over the current OCCURS DEPENDING ON count. A table with repeated keys now gives the same entry as GnuCOBOL. The plain SEARCH also follows the DEPENDING ON count. An index name used as a value prints as libcob prints it (`+000000003`).
- `EVALUATE TRUE WHEN TRUE` (and FALSE) translates; `IF` on the bare mnemonic of a switch is true, as measured on cobc 3.1.2.
- Two runtime stops are compared as stops: one side stopping in a way the other cannot name is a difference. `bigcheck` compares a run that stopped as a stop (not as the bytes it wrote first) and ignores CR LF against LF in line sequential output.
- A `.txt` data file is no longer taken for a copybook; `Needs attention`, the program purpose and the drop messages follow.
- The purpose of a program counts a `PERFORM ... UNTIL` written over two lines.
- Every behaviour added since 1.2.4 is now a test: eight programs measured on GnuCOBOL in `tests/probes/`, run on both sides.
### Changed
- `scripts/ui_check.py` is now the browser test of the page (25 checks, on a throwaway copy of the project, no sample library, nothing of yours touched). The old sample-based `audit_ui.py` is gone.
### Not done
- The length of a group with OCCURS DEPENDING ON is still its maximum (F-ODO-01). GLOBAL files and items in nested programs (F-GLO-01) and several record descriptions on one indexed file (F-MDL-01) are not supported.
- When both sides stop and neither stop can be named (not a subscript, a hang, a file status or a missing module), the two are still taken as the same stop.
## [1.2.7] - 2026-11-22
### Changed (the page)
- The home page is a dashboard, not documentation: workspace health, a five step wizard (Import, Analyze, Translate, Verify, Export) that names the next action, a funnel (imported, readable, translated, verified), a "Needs attention" list with a status badge for each program, and counts of programs, jobs, copybooks and missing copybooks.
- An empty workspace shows one large import box with the accepted file types, and the features as locked cards ("Requires a COBOL program") instead of the same message repeated.
- Documentation, AI Agent (with the MCP settings, Copy and Write, and whether they are written) and an Activity Log are pages of their own in the side bar; no samples anywhere; one Add Program button.
- Dropping or choosing files adds them at once, several programs in one drop included, with the stage shown (reading files, copybooks, CALL tree, compiling, running the original, translating). A missing copybook is reported with a Locate button that finishes the import. A program that could not be read is replaced when it is dropped again.
- An info icon in the top bar explains the product on hover; small (i) tips explain the advanced panels; "Gap filling" is "Generate missing tests", "Test strength" is "Mutation testing"; the advanced Check panels start folded; toasts sit at the bottom right.
- Upload limits are gone (records, size, request body); files stream to the server. Deleting fades the row out, then removes it.
### Fixed
- A COBOL file with Windows line ends added from the page was written with CR CR LF and refused by the compiler.
- INSPECT runs all its phrases in one pass, as libcob does (REPLACING, TALLYING, CONVERTING with a repeated source character, several patterns after one LEADING); UNSTRING with no DELIMITED BY; SET index UP/DOWN BY on an index data item; several switches in one SET; EVALUATE with WHEN > n; REWRITE without OPEN gives status 49 and FILE STATUS applies.
- A file status 3x or 4x error no longer runs AT END or INVALID KEY (nor the NOT branches).
- Two different runtime stops (a bad subscript against a hang) are no longer a match.
- The Python runtime reads the real clock; the checker pins it to the moment the COBOL ran at.
- Decimal precision in the checker's worker thread; an index data item DISPLAYs as +000000007; `FUNCTION SUBSTITUTE` with an empty pattern.
### Not done (from the 1.2.5 review)
- SEARCH ALL still scans in order (F-SRH-01); OCCURS DEPENDING ON group length (F-ODO-01); GLOBAL items in nested programs (F-GLO-01); several record descriptions on one indexed file (F-MDL-01).
- A downloaded UI test suite (`scripts/ui_check.py`) still expects the sample library (F-UI-06); `build/ui_real.py` style tests do not.
## [1.2.6] - 2026-11-22
### Fixed
- **What it does** is never blank in the workspace list: with no header comment, it is worked out from the program (files read and written, paragraphs, decisions, calculations, loops).
- Dropping a data file where COBOL is expected (the page, or the Add dialog) says so and where it goes, instead of adding it as a copybook; a binary file, a file over 8 MB and a text file with no COBOL in it are refused, and an empty dialog is not left open.
- Test Data: a file over 64 MB gets a message, not an out-of-memory page; the file is read with `FileReader` (no second copy as text); the record limit for uploaded files is 100,000 (`SEANCE_MAX_DATA_RECORDS`).
### Added
- `seance bigcheck PROGRAM FILE`: runs the real COBOL and the Python on one input file of any size, compares every output byte and says where the first difference is (`--input`, `--code-page`, `--keep`).

## [1.2.5] - 2026-11-22
### Fixed
- A program that calls a FUNCTION (`FUNCTION CURRENT-DATE` and the like) failed on its second run in the same process with `KeyError: '_FN1'`: the temporary item for a function result stayed in the program's item table. Each run now starts clean.
- The loop guard stopped a correct program at 2,000,000 steps, so a file of more than 2 million records could not be run. The limit grows with the size of the input files (8 steps per input byte); a program with no input keeps 2,000,000.

## [1.2.4] - 2026-11-22
Everything still open from the 2026-11-21 review (`docs/review/2026-11-21/findings.md`), each measured against GnuCOBOL 3.1.2.
### Fixed
- Source: a UTF-8 byte order mark no longer stops a program loading; a tab in the first seven columns of fixed format moves the
  text to column 8, as cobc reads it; an empty `PROCEDURE DIVISION.` is a program that ends at once.
- `COPY x OF lib.name` accepts a library name with periods; a constant defined as another constant keeps its text value.
- Arithmetic: `0 ** -1` and `0 ** 0` follow libcob (0 and 1, no size error); COMP-1 and COMP-2 never raise ON SIZE ERROR.
  An expression inside a function argument is a temporary field laid out as `cob_alloc_field` does (zero padded binary, 38 extra
  places on a division), so `FUNCTION MAX(A + 1, 2)` prints as the COBOL does.
- DISPLAY: a negative zero (a small negative moved into a field with fewer decimals) prints as `+0`; a COMP-5 item with `V`
  prints the stored integer with no point.
- SPECIAL-NAMES: `SYMBOLIC CHARACTERS ... IN alphabet` counts the ordinal in that alphabet; an ordinal outside 1 to 256 is a
  clear error, not a crash.
- Declaratives: an error in file B inside file A's declarative runs B's declarative (only the same file is blocked from nesting).
- Workers: `--rounds 0` checks the saved runs only; the export package finds its runtime files when run from another folder;
  a Python run that never ends stops after 120 seconds and says so; `mutate` and `fill-gaps` say when a program has no saved runs.
- MCP: a loopback `Host` header without a port is accepted.
- Page: the home cards for Business rules, Data lineage and Record viewer open that view; the "smallest failing input" demo opens
  the buggy port; focus goes to the nearest thing left after a delete; field and button borders pass WCAG 1.4.11 (3:1).
- Reports say "Notes" where they said "Needs human review"; duplicated imports and templates in the export removed.
### Checked, not changed
- `CLOSE REEL` on an indexed or relative file, and `SAME RECORD AREA` for three files, already match GnuCOBOL 3.1.2 (measured with probes).
- The NIST COBOL-85 suite: 322 of 366 programs match.
### Not done
- IEBGENER pads or cuts records to the output `LRECL` only; it does not read a later program's `RECORD CONTAINS`.
- The 96th significant digit of the transcendental functions is rounded half up; no failing example has been found for GMP's own rounding.
## [1.2.3] - 2026-11-22
### Fixed (page)
- One progress bar for Check All, drawn smoothly; re-drawing the workspace no longer replays the fade-in (the blink) or throws
  the page to the top (select-all, row checkboxes); keyboard focus stays on the box that was clicked.
- Scrolling inside Settings or any dialog or menu no longer scrolls the page behind; the page no longer shifts a few pixels when a
  scrollbar appears; leaving a page closes a Where Used or Records dialog left open.
- Skip Tour works while a check is running; a check started from a tour step cannot run twice or move the tour twice.
- Clicking a Python line finds its COBOL line from continuation lines and `def` lines too, and scrolls the COBOL pane to it;
  lines of generated record layouts say they have no COBOL line.
- A server failure answers with what went wrong instead of "Internal Server Error".
- "Needs human review" is gone: a difference the gap search finds is "Bug found", an unreached line is "Not reached".
### Changed
- The product starts with an empty workspace and no sample library (set SEANCE_SAMPLES=1 to bring it back); the hard-coded
  example on the home page, the sample tour and the sample buttons are hidden without it. The feature cards open on your own program.
### Fixed (proof and runtime, from the Antigravity review of 1.2)
- A check no longer passes when the two sides stop with different file statuses, when a last line was left open (WITH NO
  ADVANCING) on one side only, or when a form feed stands where a line end should be.
- Saved runs record the hash of the COBOL they came from; a run recorded from other COBOL is reported as stale, not replayed as proof.
- A program's own notes (SQL, CICS, unseeded RANDOM ...) appear in its report.
- DIVIDE ... REMAINDER works from the quotient cut to the receiver's scale (never rounded), and ON SIZE ERROR guards the remainder.
- A COMP-5 item overflows at the end of its bytes, so ON SIZE ERROR sees it.
- HIGH-VALUE and LOW-VALUE follow the program collating sequence (measured); a table SORT keeps its COLLATING SEQUENCE phrase.
- Paragraphs after END DECLARATIVES are not part of the last declarative; a COPY on a line whose identifiers contain EXEC is expanded;
  HIGHEST/LOWEST-ALGEBRAIC counts PIC P positions; an exported package carries editing.py and intrinsics.py.

## [1.2.2] - 2026-11-22
### Added
- LINAGE, LINAGE-COUNTER (qualified by file) and `WRITE ... AT END-OF-PAGE / NOT AT END-OF-PAGE`, following libcob's
  page logic: top lines before the first record, a plain WRITE is AFTER ADVANCING 1, overflow pads the page, writes the
  bottom lines and opens the next with the top lines.
- READ PREVIOUS and START LAST (indexed and relative files), `WRITE record IN file`, RECORD VARYING ... DEPENDING ON.
### Fixed
- Sequential files: OPEN EXTEND of a file that does not exist gives 35; WRITE after OPEN I-O gives 48; REWRITE needs a
  successful READ just before (43) and a record of the size read (44); WRITE AFTER ADVANCING leaves the last line open
  and CLOSE ends it; ADVANCING 0 writes a carriage return.

## [1.2.1] - 2026-11-21
### Fixed
- Relative files: `RELATIVE key-name` without the word KEY, REWRITE of the record last read in sequential access (status 43 when no READ came first, as GnuCOBOL gives), status 46 on a second READ after the end, and `START ... KEY GREATER OR EQUAL TO`. NIST relative-file programs matching: 12 of 24 to 21.

## [1.2.0] - 2026-11-21
### Added
- Home page: what Séance does, how to add a program, every feature with a one-click way to open it on a sample, the
  sample library, MCP settings for nine clients, and what runs today.
- MCP server for any client: a launcher with no machine paths (`python scripts/seance_mcp.py`), HTTP at `/mcp` in the
  app and standalone (`seance mcp --http`), and `seance mcp-config --client NAME|all --mode local|portable|http [--write]`.
- COPY and REPLACE done in one pass the way cobc does them, checked word for word against `cobc -E` on 470 programs.
- 65 intrinsic functions ported from libcob, with `scripts/fuzz_functions.py` comparing them with GnuCOBOL.
- ALPHABET, PROGRAM COLLATING SEQUENCE and SORT/MERGE COLLATING SEQUENCE; SAME RECORD AREA; DECLARATIVES; numeric
  paragraph names; ALTER; CORRESPONDING; RENAMES; SPECIAL-NAMES; edited pictures rebuilt and measured.
- The NIST COBOL-85 test suite as a harness (`scripts/stress_nist.py`): 319 of 366 programs match GnuCOBOL byte for
  byte (`docs/STRESS_NIST.md`).
### Changed
- Menus, header, toasts and dialogs are opaque.
- COBOL sources are read one character per byte, so literals with accented letters keep the bytes cobc compiled.
- IDENTIFICATION DIVISION comment entries are left out as cobc leaves them out.

## [1.1.0] - 2026-11-20

### Added
- The command bar searches the code as well as programs and actions. Choosing a name opens **Where Used**: every line in
  the workspace that defines, changes or reads it, grouped by program, each one a link into the code (`/api/xref`, and the
  `where_used` MCP tool, which only reads and is auto-approved in a newly written MCP config).
- **View Records** on the Test Data tab: any saved input or output file split into the fields of its record layout, with
  CSV export (`/api/records`).
- Translator: compiler directives (`>>IF`, `>>ELIF`, `>>ELSE`, `>>DEFINE`, `>>SOURCE FORMAT`, `$SET`), `REPLACE` (with `ALSO`,
  `LEADING`, `TRAILING` and `OFF`), level-78 and `CONSTANT` items, debugging lines under `WITH DEBUGGING MODE`,
  `DECIMAL-POINT IS COMMA`, several programs in one source file, `DELETE FILE`, and `LENGTH OF`. GnuCOBOL's own test programs
  now match 165 of 464 (36%), up from 141 (`docs/STRESS.md`).

### Changed
- The search button and the command bar are the same box: it opens in place, at the same size, font and position, and only
  the results slide in beneath it. Dropdowns open at the size of their field. Motion is shorter and calmer everywhere.
- A new look: layered surfaces, tinted stat tiles with a verification bar, a stronger verdict, larger titles.
- The plain-English description follows `EVALUATE` of a field ("When IN-CLASS is "F": copies .050 into WS-RATE"), reads
  cases written on one line, and covers GO TO, CALL, STRING, UNSTRING, INSPECT, SEARCH, SORT, SET and the GIVING forms.

### Fixed
- Deleting a program now also deletes its check history, so a new program of the same name starts clean.
- A level-88 with one value was described as "'Y' to None".
- The Overview cut long record layouts off after a few fields.

## [1.0.0] - 2026-11-20

First release.

### Proof
- Every check replays each saved run of the real COBOL (compiled with GnuCOBOL 3.1.2) through the Python and compares
  every output file, everything displayed and the return code, byte for byte. Then Hypothesis generates fresh input
  from the record layouts, runs both programs, and shrinks the first difference to the smallest input that shows it.
- Statement coverage of the saved runs, with the COBOL lines no run reaches listed as needing review.
- A receipt with each verdict: SHA-256 of the COBOL (including copybooks and called programs), the Python and the test data.
- Test strength by planted bugs, and gap filling: for each planted bug the saved runs miss, a search for an input that
  tells it apart from the original. Inputs the real COBOL agrees with are saved as test sets; an input where the COBOL
  and the original Python disagree is reported as a real mismatch and never saved. A change that never alters the
  output at its edge is reported as likely equivalent, with the evidence.
- Parallel runs against output from your own mainframe, with GnuCOBOL run on the same data so the two can be compared.
- Check history, and reports as Markdown, HTML, JSON and JUnit (`seance check-all --junit` for a build pipeline).

### Translation
- A rule-based COBOL-to-Python translator over a byte-accurate runtime: DISPLAY, COMP-3, COMP, COMP-5, COMP-1/2,
  BINARY-CHAR to BINARY-DOUBLE, tables and REDEFINES, sign positions, P scaling, edited pictures, ROUNDED and the
  ROUNDED MODE phrases, ON SIZE ERROR, STRING, UNSTRING, INSPECT, SORT and MERGE, CALL with LINKAGE, indexed,
  relative, sequential and line-sequential files, PERFORM in all its forms including FOREVER.
- Embedded SQL and CICS through precompilers and shared bridges in C and Python, both on SQLite; JCL batch jobs with
  SORT and IEBGENER steps.
- Every Python line names the COBOL line it came from. A statement the translator cannot handle raises an error naming
  that line, so a check fails there instead of passing quietly. Known gaps are stated when a program is added.
- A stress test over GnuCOBOL's own test programs (`scripts/stress_translate.py`, results in `docs/STRESS.md`).

### Understanding
- Paragraph flow graph, dead code, complexity, business rules in plain English with Gherkin, data dictionary, field
  lineage and dependencies, all from the source with no model involved.
- An assessment of the whole workspace with migration waves, as a table, a graph and CSV.

### The app
- A local web app: program list, command palette (Ctrl K) that opens at the search button, keyboard shortcuts,
  settings, a guided tour with a sample library, and an empty workspace to start from. Each action is offered in
  one place. Animation follows the reduced-motion setting; colors keep WCAG AA contrast.
- Standalone export: the Python with its runtime, a `run.py` for whole files, and a pytest suite of every saved run.
- A setup check in the About dialog, and a notice when the open page is older than the server.

### Setup and tooling
- `pip install -e .` gives a `seance` command. `scripts\setup.ps1` does everything on Windows: the virtual
  environment, GnuCOBOL 3.1.2 (downloaded and checked against a fixed SHA-256), and a setup check.
- `seance setup`, `seance doctor`, `seance --version`, and an overview of the commands when `seance` runs with no arguments.
- Tested from a fresh clone with no GnuCOBOL on the machine: `scripts\setup.ps1` downloads, checks and unpacks it, then the
  whole test suite passes.
- An MCP server with 13 tools, so Kiro can describe programs, run the real COBOL, draft, check and strengthen tests.
  `seance setup --mcp-config` points Kiro's settings at the folder it runs in.
- `scripts/check_rules.py` checks the repository against the Kiroween rules and the project's steering rules.

### Fixed before release
An independent review (`docs/review/2026-11-20/`) found these; each has a test in `tests/test_review_fixes.py`:
- Two programs that both stopped with an error compared as equal, so a Python crash could pass. Now only the
  runtime's own `CobolError` counts as the same stop.
- Binary and packed record files were split at bytes 0x0A and 0x0C as if they were print files.
- UNSTRING with a pointer outside the sending field, MOVE of text with a sign or a decimal point to a number, and
  INSPECT on signed numbers did not match GnuCOBOL.
- The exported test suite accepted any exception where the COBOL had stopped.
- The receipt hashed only the main source file.
- Requests to `http://[::1]` were refused; dialogs did not return focus to the control that opened them.

### Known limits
See "Limits" in the README: Windows first, `DECIMAL-POINT IS COMMA`, compiler directives, REPLACE and nested programs
are not translated yet, gap filling does not cover SQL and CICS programs, and IMS, REPORT and SCREEN sections are not
supported.
