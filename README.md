# Séance

**Rewrite COBOL in Python, and prove it gives the same answers.**

Migrating COBOL rarely fails because the new code is hard to write. It fails because nobody can show the new code
behaves exactly like the old: the same rounding, the same truncation, the same signs, on every record. Séance runs the
original COBOL and the Python side by side and compares every output, byte for byte.

1. **Add your COBOL.** Drop the program, the programs it CALLs and its copybooks (or a JCL job). Séance compiles it with
   GnuCOBOL and records what it really does on edge cases, random records and the values it finds in the code.
2. **Understand it.** Static analysis shows the paragraph flow, the dead code, the complexity, the business rules in plain
   English, the data dictionary and where every output field comes from. An assessment page does the same for the whole
   workspace and orders the migration.
3. **Get a Python draft.** A rule-based translator writes the Python statement by statement. Every line is tagged with
   the COBOL line it came from. Anything it cannot translate raises an error naming that line, so a check fails loudly
   instead of passing quietly.
4. **Check and measure.** Run the check against the real COBOL, or against the output your own mainframe produced. Then
   measure test strength: Séance plants small bugs in the Python one at a time and shows which ones the saved records miss.
5. **Take it with you.** A standalone Python program with a `run.py` that processes a whole file the way the batch job
   did, plus a pytest suite of every saved run. It needs only Python 3.10 or newer.

## Quick Start (Windows)

You need Python 3.12 or newer and about 700 MB of disk space for GnuCOBOL.

```powershell
.\scripts\setup.ps1      # .venv with the seance command, GnuCOBOL 3.1.2 (an 82 MB download, SHA-256 checked), a setup check
.\scripts\run.ps1        # opens http://127.0.0.1:8000
```

The same steps by hand:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\seance setup     # or unpack gnucobol-3.1.2-windows-mingw-x64.7z from release 3.1.2-20230124
                                   # of github.com/mridoni/gnucobol-binaries into tools\gnucobol\
.\.venv\Scripts\seance doctor    # checks Python, packages, GnuCOBOL, a test compile, the workspace, Kiro's MCP settings
.\.venv\Scripts\seance serve
```

Any `cobc` already on PATH also works; on Linux or macOS, install GnuCOBOL 3.1.2 with your package manager.
Séance runs from the folder you cloned: that folder is its workspace, so install it in place (`pip install -e .`), not into
another environment. `seance` with no arguments lists the commands. The workspace starts empty. The first time you open the app, a short tutorial explains the five steps (it reopens under Settings, Help). Add your own COBOL by dropping
files on the page or select **Try a Demo**. A demo loads a bundled program, two Python implementations and saved
test data into your workspace. It will not replace your own program of the same name.

**One-minute live demo:** Choose **Try a Demo → Load Loan Demo**, then **Run Check**. Run it again with the
**Hand-written port (floats)** selected to see how a failing port differs. To load it from a shell:
`python -m seance samples load loan`.

## The App

**Finding your way**

| | |
| --- | --- |
| **Program list** (left) | Every program with its status dot and the status in words. Filter it, or hide it with `Ctrl B`. On a phone it is a drawer. |
| **Search** (`Ctrl K`, or `/`) | Jump to any program or run an action: add, check all, go to a tab, export, settings. |
| **Tabs** (`1` to `6`) | Overview, Code, Analysis, Check, Try Input, Test Data. The address always shows where you are, so Back, Forward and reload work. |
| **Status line** | The last verdict, lines compared, coverage and age, visible on every tab. A check keeps running while you look at another program. |
| **Shortcuts** (`?`) | `A` add, `R` run the check, `[` and `]` previous and next program, `G` then `W` workspace. |

Lists and menus are the app's own, so they look and behave the same everywhere and work from the keyboard.

**Workspace.** Totals, filters by result (matched, restless, needs attention, not checked) and by kind (indexed, SQL, CICS,
JCL, CALL ...), sorting, list or cards, and **Check All** with progress. Tick rows to check or delete several programs at
once, or use the menu at the end of a row. The **Migration review** panel filters the list to the programs that need attention,
have not been checked, or currently match. Pin a program from its three-dot menu to keep it first in the workspace and sidebar.

**Assessment** (sidebar, or search for it). One table for everything in the workspace: lines, statements, complexity rating,
GO TOs, CALLs, files, dead code, translation readiness and the last verdict. Click a heading to sort. Below it, a dependency
graph (who calls whom, who reads and writes which file) and the **migration waves**: programs that depend on nothing else
first. Export it as CSV.

**A program**

| Tab | What it does |
| --- | --- |
| **Overview** | Every file it reads, writes or updates with its record layout, and a line-numbered description generated from the COBOL. For a job: its steps, programs and data sets. |
| **Code** | COBOL beside Python, including the programs it CALLs. Click a Python line to find its COBOL line. Lines no saved run reaches are marked. Edit the Python in place (unsaved edits are kept when you change tab). |
| **Analysis** | Size and complexity figures; the **paragraph flow** drawn as a graph (PERFORM, GO TO, fall-through, and paragraphs nothing can reach); **business rules** in plain English with their line numbers, exportable as Gherkin; a **data dictionary** with where each field is read and written (CSV); **lineage** from input fields to output fields; and the files, calls, copybooks, SQL tables and CICS resources it depends on. |
| **Check** | "Spirit Matched" or "Spirit Restless", lines compared, random runs, coverage, a receipt (hashes of the COBOL, the Python and the test data), the smallest failing input and field-by-field differences. A mutation test, and the **history** of every check. Search reported differences by file, field or output and switch between saved runs and the random run. |
| **Try Input** | Type input or replay a saved set; both programs' output side by side. Databases and CICS screens are shown as tables and terminal screens. |
| **Test Data** | The saved sets, **Record Again**, upload of your own files (ASCII or EBCDIC), and **parallel runs**: give the data a real job read and the output your own mainframe wrote, and the Python is checked against that. Séance also runs GnuCOBOL on the same data and tells you whether it agrees with your mainframe. |

If a random check finds a mismatch, use **Save as Regression** to put its exact inputs in Test Data. Séance runs the original
COBOL again to record the expected output. After changing the Python, use **Run Saved Tests Only** for a quick retest without
generating new inputs. Use **Run Check** for both saved and random cases. In **Test Data**, **Verify This Set** compares just
one saved set against its stored COBOL or mainframe output without replacing the last program-wide report. If test data
changes after a program-wide check, Séance marks that report out of date.

Use **Code → Translate Again** to preview the changes before applying a replacement. If your saved Python or the COBOL
changes after the preview, Séance asks you to review it again. **Test Draft** replays saved test data against the preview without replacing the Python or its last report. It does not run new random checks. **Restore Previous Python** previews the backup and swaps
it with the current version, so neither version is lost.

**Export** gives the Python file, a standalone package with a pytest suite of the saved runs, and the check report as HTML
(one page to share or print), Markdown or JSON. The business rules export as a `.feature` file. **Settings** covers density,
text size, animation, code display, random runs per check and the workspace defaults.

**The tutorial.** On first launch, and under Settings, Help at any time: a five-step explanation of how Séance works. Open the loan or payroll demo from the empty workspace, the Help menu, or search.
These examples become ordinary workspace programs and can be deleted like your own.

**Find anything.** The command bar (Ctrl K) searches programs, actions and the code itself: type part of a field or
paragraph name to see every program that uses it, then open **Where Used** for each line that defines, changes or reads it.
**Look inside the data.** On Test Data, **View Records** splits any saved input or output file into the fields of its
record layout, with CSV export.

## Adding Your Work

- **A COBOL program:** drop it, the programs it CALLs and its copybooks anywhere on the page, or paste it. Fixed and free
  format both work. The name is filled in from PROGRAM-ID.
- **A JCL job:** drop the `.jcl` file. The programs it runs must already be in the workspace (found by PROGRAM-ID); SORT,
  IEBGENER and IEFBR14 are built in.
- **From the command line or Kiro:** put the files in `legacy/<name>/<name>.cbl` and run `python -m seance record <name>`
  and `python -m seance translate <name>`.

## Sample Library

Fifteen programs ship in `samples/`, not in your workspace. The loan and payroll demos can be loaded from the app.
Load any bundled program with `python -m seance samples load NAME`.

| Group | Samples |
| --- | --- |
| Start here | payroll (with a buggy float port), accounts, loan (with a port that crashes), interest, inventory |
| Real programs | account_report (CBL0011), add_amounts (ADDAMT), table_search (SRCHBIN): unchanged Open Mainframe Project course programs, CC-BY-4.0, see `SOURCE.md` beside each |
| Files, CALL and SORT | customer_master (indexed), order_pricing (CALL), transaction_sort (SORT), seat_bookings (relative) |
| SQL, CICS and JCL | payment_posting (EXEC SQL), customer_inquiry (EXEC CICS), nightly_batch (a four-step job) |

```powershell
python -m seance samples list        # what is available, and what is loaded
python -m seance samples load payroll
python -m seance samples remove      # removes every loaded sample, nothing else
```

## What COBOL It Runs

The lists are served by `/api/about` and shown in the app, from `seance/config.py`.

**Works today:**

- Fixed and free format, including IBM-style source (a missing period after PROGRAM-ID is fixed and reported)
- Sequential, line sequential, **indexed** (VSAM KSDS style, with alternate keys) and **relative** files: READ by key,
  READ NEXT, START, WRITE, REWRITE, DELETE, INVALID KEY, FILE STATUS, OPTIONAL files
- **CALL** between programs in the same folder: LINKAGE SECTION, BY REFERENCE / BY CONTENT, GOBACK, EXIT PROGRAM,
  CANCEL, IS INITIAL, ON EXCEPTION, RETURN-CODE
- **SORT and MERGE** (USING/GIVING, INPUT/OUTPUT PROCEDURE with RELEASE and RETURN), and SORT of a table, which
  reproduces the C runtime's unstable order exactly
- Console programs (DISPLAY, ACCEPT)
- Packed (COMP-3), binary (COMP, COMP-5) and display numbers anywhere; OCCURS, REDEFINES, level-88s, COPY REPLACING
- MOVE, COMPUTE, arithmetic verbs, IF, EVALUATE, every PERFORM, GO TO, NEXT SENTENCE, STRING, UNSTRING, INSPECT,
  SEARCH, SEARCH ALL, SET, INITIALIZE, reference modification, intrinsic FUNCTIONs, edited pictures
- Mainframe data in **EBCDIC** (code pages 037, 1140, 500, 273, 1047), converted field by field: text and zoned
  numbers change code, packed and binary fields keep their bytes
- Floating point (COMP-1, COMP-2), P scaling (`999PP`, `VPP99`), CALL ... RETURNING, variable-length records
- **Embedded SQL** (EXEC SQL): SELECT INTO, cursors (DECLARE, OPEN, FETCH, CLOSE), INSERT, UPDATE, DELETE including
  WHERE CURRENT OF, SQLCA, WHENEVER, indicator variables, DSNTIAR
- **CICS** (EXEC CICS): READ (EQUAL, GTEQ, GENERIC, UPDATE), WRITE, REWRITE, DELETE, browsing (STARTBR, READNEXT,
  READPREV, ENDBR), SEND TEXT/MAP, RECEIVE/RECEIVE MAP, temporary storage and transient data queues, RETURN TRANSID with a
  COMMAREA, LINK, XCTL, ABEND, HANDLE CONDITION, HANDLE AID, RESP/RESP2, DFHRESP, DFHAID, the EIB
- **JCL jobs**: steps that run programs, SORT/DFSORT, IEBGENER and IEFBR14, COND and IF/THEN/ELSE, temporary data sets
  (`&&TEMP`) passed between steps, in-stream data

**How SQL and CICS run without a mainframe.** Like the IBM precompilers, Séance rewrites each EXEC SQL or EXEC CICS
into ordinary COBOL that CALLs a bridge, on the same source lines. The COBOL side links a small C bridge; the Python
side has a Python bridge with the same rules. Both work on one SQLite database, seeded the same way, so both
programs start from the same tables, VSAM files, queues and screens, and are compared on the state they leave. A
CICS transaction is replayed pseudo-conversationally: each RETURN TRANSID starts the next turn with the COMMAREA it
returned and the next screen the user typed (ENTER, PF keys, CLEAR, PA keys, with MAPFAIL where CICS gives it).
This proves the Python does what the COBOL does against the same data. It does not prove DB2-specific SQL
behaviour that SQLite does not share; SQL the bridge cannot run is reported, not guessed.

**Not yet:** IMS (EXEC DLI), REPORT and SCREEN sections, BMS map source (the symbolic map copybook is used), dynamic
CALL of programs that are not in the folder. A program that uses them is still accepted when it compiles;
untranslatable statements raise an error naming the COBOL line, so the check fails there instead of passing quietly.

**Real-world test:** the 30 programs of the Open Mainframe Project COBOL course. 24 translate with no gaps and match
byte for byte, including CBL0033, which CALLs another program, and the three DB2 programs CBLDB21, CBLDB22 and
CBLDB23. The other 6 cannot be checked: five are lab exercises with deliberate compile errors and one loops forever.

## How the Checking Works

- **Byte-accurate runtime:** every 01 record is a byte buffer laid out the way GnuCOBOL lays it out. Behaviour was
  measured with probe programs (file status codes, RETURN-CODE across CALL, sort stability, record initial values,
  edited-picture overflow).
- **A test case is a whole run:** every input file plus console input. Both programs run on it with the same fixed
  clock; every output file, everything displayed and the return code are compared. Indexed and relative files go
  in and out of the real COBOL through generated loader and unloader programs.
- **Saved sets:** edge values from the layout and from the code (level-88s, literals the program compares against and
  every WHEN of an EVALUATE), random records whose transaction keys are drawn from the generated master, a run with
  input files missing (when the program checks FILE STATUS), and any files you upload.
- **Random runs each check:** Hypothesis generates fresh input; the first failure is shrunk to the smallest input.
- **Coverage:** the saved runs are replayed under a line tracer; COBOL statements no run reaches are listed as
  needing review, because a difference there would go unseen.
- **Mutation test:** small bugs planted in the Python one at a time must each be caught by the saved runs.
- **Gap filling:** for each planted bug that slips through, Séance searches for an input that tells it apart from the original
  (it steers by the program's own comparison operands), runs that input through the real COBOL, and saves it as a test set
  only if the COBOL agrees with the original Python. If the COBOL disagrees, the Python has a bug the saved sets missed, and it is
  reported, not saved. A change that never alters the output when its edge is reached on several inputs is reported as
  *likely equivalent*, with the evidence. Everything else unresolved is marked as needing human review.
- **Receipt:** SHA-256 of the COBOL source, the Python and the test data, so a verdict cannot be reused for other code.
- **Parallel runs:** a set whose expected output is what your mainframe wrote. The Python is checked against it, and GnuCOBOL
  is run on the same data so a difference between GnuCOBOL and your system shows up instead of hiding.
- **History:** every check is kept (verdict, lines, coverage, the three hashes), so a program's record can be read back.

## How It Compares

Séance is a local, deterministic verification tool. The products below are enterprise platforms; most of them generate Java
and use AI, which Séance deliberately does not. The full table, the sources and the list of what Séance does not do are in
[docs/COMPARISON.md](docs/COMPARISON.md). `·` means not found in the vendor's public documentation that I read.

| | Séance | AWS Transform | IBM ADDI, Bob for Z | Google MAT, Dual Run | Mechanical Orchard | Rocket Enterprise Analyzer |
| --- | --- | --- | --- | --- | --- | --- |
| Flow and dependency graphs | ✓ | ✓ | ✓ | ✓ | · | ✓ |
| Data lineage, data dictionary | ✓ | ✓ | lineage | · | lineage | · |
| Business rules extracted | ✓ (fixed rules, Gherkin) | ✓ (AI, Gherkin) | ✓ | ✓ | ✓ | ✓ |
| Assessment of a whole estate, migration waves | ✓ | ✓ | ✓ | ✓ | · | ✓ |
| Runs the original program for the expected answer | ✓ locally | · | · | ✓ on the mainframe | ✓ | · |
| Parallel run against your own output | ✓ | ✓ | · | ✓ | ✓ | · |
| Failure shrunk to the smallest input | ✓ | · | · | · | · | · |
| Generated tests | ✓ | ✓ | ✓ | · | ✓ | · |
| Mutation testing, coverage, hash receipt | ✓ | · | · | · | · | · |
| Check history, CI output | ✓ | · | · | · | · | · |
| Explanations and chat | · | ✓ | ✓ | ✓ | · | ✓ |
| Generates Java or C# | · | ✓ | ✓ | partners | ✓ | · |
| Works offline, no account | ✓ | · | · | · | · | · |

Also compared in the full document: Heirloom, TSRI, Astadia, CAST Imaging and Raincode. Passing differential tests is strong
evidence, not a proof for every input.

## Settings

In the app: **Settings** (gear icon), saved in the browser. For checks, in `seance/config.py`, read from the environment (`python -m seance serve --port N` changes the port):

`SEANCE_ROUNDS`, `SEANCE_MAX_ROUNDS`, `SEANCE_VERIFY_TIMEOUT`, `SEANCE_COMPARE_TIMEOUT`,
`SEANCE_MUTANTS`, `SEANCE_MAX_DATA_RECORDS`, `SEANCE_RANDOM_RECORDS`, `SEANCE_RUN_TIMEOUT`.
The server's address is `SEANCE_HOST` (default `127.0.0.1`; only `127.0.0.1`, `localhost` and `::1` are answered) and `SEANCE_PORT` (default `8000`).

## Your Workspace

| Folder | What is in it |
| --- | --- |
| `legacy/<name>/` | The COBOL (or JCL), its copybooks and called programs |
| `fixtures/<name>/` | The saved runs of the real COBOL |
| `migrated/<name>.py` | The Python for it |
| `docs/specs/<name>.md` | The generated description |
| `build/` | Compiled programs and check reports (safe to delete) |

These are git-ignored here, so the product repository stays clean. Remove those lines from `.gitignore` if you want to
version your own migration work in this repository.

## Security Model

Séance compiles and runs code you give it, so treat it like a local dev server. `SECURITY.md` has the details.

- It binds to 127.0.0.1 and rejects requests addressed to any other host name, which blocks DNS rebinding.
- Every request that changes anything must be JSON and carry a random per-launch token that only the page it serves contains.
- It does not sandbox your code beyond timeouts. Do not run COBOL or Python you do not trust, and do not expose the port.

## Kiro Integration

- **MCP server** (`seance/mcp_server.py`, registered in `.kiro/settings/mcp.json`) with these tools: `list_programs`,
  `describe_program`, `describe_layout`, `run_legacy_program` (input files and console input), `record_legacy_fixtures`,
  `draft_python`, `verify_migration`, `measure_test_strength`, `fill_test_gaps`, `extract_business_rules`, `assess_workspace`,
  `where_used`, `list_samples`, `load_sample` (14 tools; the ones that only read are auto-approved).
- **Steering** (`.kiro/steering/`): product rules and COBOL-to-Python rules.
- **Hook** (`.kiro/hooks/`): re-verifies when a file in `migrated/` is saved.
- **Spec** (`.kiro/specs/seance/`): requirements, design and tasks.
- **Rules check** (`scripts/check_rules.py`, also run by the tests): the Kiroween submission rules and the steering rules, as code.

The MCP server works in any MCP client, not only Kiro, and three ways: `python scripts/seance_mcp.py` (a launcher that
finds this folder's `.venv` from any Python and any folder, so a committed settings file has no machine paths), the
full path of this machine's `.venv` Python, or the URL `http://127.0.0.1:8000/mcp` while the app runs.
`seance mcp-config --client kiro --mode portable --write` writes `.kiro/settings/mcp.json` in the portable form, keeping
other servers and settings; `--client all` prints the settings for VS Code, Cursor, Claude Code, Claude Desktop,
Windsurf, Gemini CLI, Antigravity and Codex. `docs/MCP.md` has the details, and `seance doctor` checks the Kiro file.

## Command Line

```powershell
. .\scripts\env.ps1                       # GnuCOBOL on PATH for this shell
python -m seance serve                    # the app, on 127.0.0.1 only
python -m seance setup                    # GnuCOBOL 3.1.2 into tools\gnucobol (Windows); --mcp-config for Kiro
python -m seance doctor                   # check this machine, with a fix for each problem (--json for scripts)
python -m seance check-all --junit out.xml  # every program and job; exit code 1 if any is restless (for CI)
python -m seance samples list             # the sample library
python -m seance analyze accounts         # what Séance understood about the program
python -m seance translate accounts       # write the Python draft
python -m seance verify accounts          # check it against the real COBOL
python -m seance mutate accounts          # measure test strength
python -m seance fill-gaps accounts       # find inputs that catch what the tests missed, and save them
python -m seance export accounts          # build\accounts_python.zip
python -m pytest                          # over 250 tests, including differential tests against GnuCOBOL
python scripts\stress_nist.py --fetch     # then: python scripts\stress_nist.py NC SM IX ... (see docs/STRESS_NIST.md)
python scripts\fuzz_functions.py --rounds 5   # intrinsic functions against GnuCOBOL on random arguments
python scripts\check_rules.py             # the submission and steering rules
python scripts\stress_translate.py --fetch run_fundamental   # then: ... run_fundamental --workers 4  (see docs/STRESS.md)
python scripts\ui_check.py                # 89 checks that drive the real UI in Edge (app must be running, workspace empty)
python scripts\audit_ui.py                # scripted audit of every screen: contrast, names, tap targets, dropdowns, errors
python scripts\shots.py                   # screenshots of every main screen into build\shots
```

The tests load the sample library into the workspace for the run and remove it afterwards.

## Limits

- Windows-first. The COBOL runtime is the MinGW build of GnuCOBOL 3.1.2.
- A pass is strong evidence, not a proof for every possible input. Test Strength shows where the evidence is thin.
- The translator and the description are rule-based, not an LLM. They never guess: what they cannot read is marked.
- SQL and CICS run on SQLite through bridges, not on DB2 or a CICS region. Both programs see the same data, so a
  match proves the translation; it says nothing about DB2 behaviour SQLite does not share.
- HANDLE CONDITION and HANDLE AID take effect in source order, not in the order they run. That is the same for
  programs that set handlers before using them, which is the usual style; a program that sets them on different
  paths would need RESP instead.
- The analysis is static. It reads the source and does not execute it, so a paragraph reached only through ALTER or a computed
  CALL is reported as unreferenced or dynamic, and lineage follows MOVE, COMPUTE, arithmetic, STRING, UNSTRING, READ INTO and
  WRITE FROM but not SQL or CICS data movement.
- Gap filling does not cover SQL and CICS programs: their inputs are tables and screens, which the search cannot vary yet.
- The translator does not do POINTER items, the exception functions (`EXCEPTION-STATUS`), the `FORMATTED-DATE` family, or
  GLOBAL data shared between programs of one file. A program that uses them is accepted; an untranslatable statement raises
  an error naming its line, so the check fails there. `docs/STRESS.md` measures the translator against GnuCOBOL's own test
  programs (165 of 464 usable ones match; the suite is deliberately full of edge cases).
- Unsigned DISPLAY fields with `BLANK WHEN ZERO` and an implied decimal point follow GnuCOBOL 3.1.2, including its extra
  storage byte where digits follow `V`. Combining `BLANK WHEN ZERO` with `P` scaling in a plain numeric picture is not supported.
  An indexed file with several record descriptions that share a key name is refused (qualify the name with OF).
- `seance bigcheck` reads the whole input and both outputs into memory: for a file larger than the machine's memory, split it.
  The commands work on the workspace of the folder Séance is installed in, so run them from there.
- IMS and the REPORT and SCREEN sections are the main things to add next.

## Documentation

| File | What is in it |
| --- | --- |
| `CHANGELOG.md` | What each release contains |
| `THIRD_PARTY.md` | What is not ours, and the licences |
| `docs/hackathon/SUBMISSION_CHECKLIST.md` | Kiroween 2026: the rules, what is done, what only you can do |
| `CONTRIBUTING.md` | Setting up for development, the checks to run, the rules the code follows |
| `SECURITY.md` | What Séance does that matters for security, and how to report a problem |
| `docs/COMPARISON.md` | Ten products that do part of this job, and where Séance differs |
| `docs/STRESS.md` | The translator measured against GnuCOBOL's own test programs |
| `docs/STRESS_NIST.md` | The NIST COBOL-85 suite: 325 of 366 programs match GnuCOBOL byte for byte |
| `docs/review/ANTIGRAVITY_PROMPT_1.2.md` | The prompt for an independent bug hunt with Antigravity |
| `docs/review/` | An independent review, the prompt that ran it, and how each finding was resolved |
| `.kiro/specs/seance/` | Requirements, design and tasks |
| `docs/hackathon/` | The Kiroween demo script and write-up |

License: MIT.

Séance began as an entry to Kiroween 2026 (Resurrection). The earlier submission notes are in `docs/hackathon/`.


### Daily migration work

Start on the dashboard for the suggested next step and recent program tabs. Search by program, ID, description or kind.
Use **Try Input** to compare matching typed data. After a run, name it and select **Save Test** to replay that exact input
in future checks. Expected output is always recorded from real COBOL. In **Test Data**, search and filter sets by source, or
sort by name or size. **Export Handoff** downloads workspace verification status and next steps without attaching your code
or input data.
