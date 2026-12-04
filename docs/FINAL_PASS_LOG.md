# Final pass log

Branch `final-submission` (from `seance-unified-v1.2.20`, with `takeover` merged in). Times are UTC. Another agent can resume
from this file alone: the last entry says what is next.

## Clock
- Deadline: 2026-12-04 14:00 PT = 22:00 UTC = 2026-12-05 03:30 IST. The Devpost rules page says the Submission Period ends
  "December 4, 2026 (2:00 pm Pacific Time)". Note: 2026-12-04 is a **Friday**; the brief calls it Thursday. The dates are right.
- Code freeze: 14:00 UTC. Assets done: 18:00 UTC. Owner submits by 21:00 UTC.
- Phase 0 started at **11:12 UTC on 2026-12-04**. The brief's schedule wanted Phase 1 green by 2026-12-03 22:00 UTC and Tier 1
  done by 2026-12-04 08:00 UTC, so this pass started about 14 hours behind. Cut per section 16: all of Tier 3 and Tier 2, and
  T1.2 (certificate). T1.1 and T1.3 are time-boxed. T1.4, T1.5, integration, the gates and the video stay.

## Environment (measured)
Windows 11 (NT 10.0.22631), Python 3.12.10, `cobc (GnuCOBOL) 3.1.2.0` (bundled, from `seance setup`), Microsoft Edge 158.0.4370.45,
Playwright with Edge, axe-core 4.14.1 (from axe-playwright-python), Node 19.6.1 (only for `node --check`).
Git identity for new commits: `Sidd170111`, as the operator set for the takeover commits earlier in this session.

## Judging criteria (Devpost rules page, read in Edge on 2026-12-04)
Five equally weighted criteria, each 20% (10 points): **Potential Impact**, **Technological Implementation** (how thoroughly and
skillfully the project uses Kiro), **Design**, **Innovation/Idea**, **Presentation** (the video and the pitch).
Video: public on YouTube; it "should be less than three (3) minutes. Judges are not required to watch beyond three minutes".
Repository: public on GitHub, open source licence visible in About, `/.kiro` at the root and not in `.gitignore`.
Judges need access to "a website, functioning demo, or a test build". Bonus blog: published during the Submission Period and
mentions the Kiroween 2026 hackathon. Social Blitz: the post must start with `#KiroweenHackathon26`.

## Baselines (measured on this machine)
| Branch (head) | pytest | ui_check | check_rules | NIST |
| --- | --- | --- | --- | --- |
| master (`abcdf9a`) | 275 passed | 32 of 32 only with `cobc` on PATH; with the bundled GnuCOBOL alone it stalls (the throwaway server cannot find `cobc`) | 20 of 20 | 325 of 366 |
| takeover (`ac13fa1`) | 284 passed | 51 of 51 | 21 of 21 | 325 of 366 |
| seance-unified-v1.2.20 (`714cd32`) | 441 passed (239 s) | **fails**: 15 checks pass, then a timeout waiting for `#receipt` (no `cobc` for the throwaway server). With `cobc` on PATH: 126 of 132, 6 failures (5 axe label-in-name, 1 documentation-page check) | 19 pass, 1 warn (write-up questions) | 325 of 366 |

master and takeover were measured earlier in this session; unified was measured in a worktree at 11:16-11:25 UTC.
NIST per module, the same on all three: NC 77, SM 13, IC 17, SQ 80, RL 21, IX 24, ST 20, SG 13, OB 3, IF 43, RW 0, DB 14.

## Phase 1: integrate
11:2x `git switch -c final-submission origin/seance-unified-v1.2.20`, `git merge --no-ff origin/takeover`. Seven files conflicted,
as the brief said. Resolution, per file:
- `seance/doctor.py`: takeover's skip message (no deleted `audit_ui.py`), unified's ok message ("Edge or Playwright Chromium", true for unified's ui_check).
- `seance/samples.py`: unified's docstrings (both sides had removed the stale "guide" text).
- `docs/hackathon/SUBMISSION_CHECKLIST.md`: unified's rows; counts are re-measured at the freeze.
- `docs/hackathon/KIRO_WRITEUP.md`: unified's text; each of its five `[Confirm ...]` questions now also says the answer was filled in from repo evidence (takeover's note).
- `CHANGELOG.md`: takeover's Unreleased block above unified's 1.2.14-1.2.20 entries.
- `scripts/ui_check.py`: both sides' checks. Takeover's `cobol_env()` for the throwaway server on unified's free port; takeover's checks run at desktop width after unified's phone-width demo check.
- `web/index.html` [MAX]: three hunks. Unified's header, saved-test-set panel and settings rows (labels tied with `for=`), plus takeover's brand-link name and `h2` settings headings. The other 12 takeover page changes auto-merged; a script checked each one (all present; the "Actions" header is unified's own `scope="col"` version).
- `node --check` on both pages' scripts: OK. `recorder.compile_legacy` still holds the SYSTEM refusal, and Proof Lab, Repair Replay, scenarios and saved regressions all compile through it (`lab_challenge.py`, `scenario.py`, `regression.py`), so they are covered.

11:29-11:38 full run on the merge commit `226c36a`: check_rules 20 pass 1 warn, pytest **450 passed** (213 s), ui_check 146 of 151
(5 axe label-in-name failures on the search button `#palOpen`), NIST 325 of 366.
11:40 fix: the search button's `aria-label` repeated its visible text without the shortcut; removed it (`13335f2`). ui_check **151 of 151**.
11:45 pushed `final-submission`.

## Phase 2: decisions (11:50 UTC)
`docs/DECISIONS.md`: D1 two static pages, one rule; D2 Evidence Bench stays in Proof Lab; D3 the OpenAI/Claude review is
**removed** (its dialog did not show everything it sent, and nothing proved the app stays offline); D4 the demo entry is not
changed (deviation, owner to decide); D5 14 MCP tools, unchanged; D6 version 1.3.0.
D3 done at 11:52: module, route, Proof Lab panel and dialog, tests and ui_check steps removed; `tests/test_offline.py` added.

## Phase 3: features (from 11:55 UTC)
Cut at the start, for time: all of Tier 3 and Tier 2, and T1.2 (certificate and `reproduce`).
- **T1.1 explain (DONE, 11:57-12:05).** Spec first (`.kiro/specs/explain-difference`). Measured against GnuCOBOL with the
  payroll float port: OUT-TAX 9998.46 vs 9998.45 and OUT-GROSS 77954.54 vs 77954.53, both Rounding, and one Size error or
  overflow (OUT-GROSS 479835.20 in COBOL; the Python value 1479835.20 has one digit too many). The brief's example
  (40149.20 vs 40149.19) did not come up in these runs, so it is not claimed. Loan float port: one cent Rounding and Size
  error records, and its ZeroDivisionError stays a run difference. Repair Replay: the rounding bug is Rounding with the
  COBOL's ROUNDED lines 37 and 41 as evidence; the status bug is Unclassified (OUT-INTEREST 0.00 vs -1200.00).
- **T1.3 Kiro (DONE, not verified in Kiro).** Agent `.kiro/agents/cobol-migrator.md` (format checked against the kiro.dev
  configuration reference), hook `.kiro/hooks/reverify-after-task.json` made with Kiro's `createHook` tool (it wrote to the
  Kiro workspace root, one folder up, and was moved into the repo), `docs/hackathon/KIRO_RUN.md`.
- **T1.5 gates (DONE).** ui_check: widths 1920, 1366, 1024 on 11 pages; reduced motion; keyboard-only Repair Replay and Run
  Check; AA contrast on both results (disabled controls skipped, WCAG 1.4.3); Add Program at the top right.
  Found and fixed on the way: the search button's label (axe), a docs-page check that read the page too early.
- **T1.4 judge's path (PARTIAL).** README top: headline, measured numbers, three-line quick start, the 60-second demo.
  `docs/RELEASE_NOTES.md`. The two screenshots and the release zip are assets, made after the freeze.
- 12:18 CI on `4fc7d88`: test and browser jobs both passed on GitHub's Windows runner (the browser job also passed on
  `13335f2`), so `continue-on-error` was removed from the browser job.

## Fresh-clone test (12:19-12:22 UTC, `4fc7d88`)
Clone from GitHub, `scripts\setup.ps1` (156 s, GnuCOBOL downloaded, doctor 8 ok), `samples load loan` and `payroll`,
`verify loan` (Spirit matched, 4 s), `verify payroll --impl migrated.payroll_naive` (Spirit restless, exit 1, and the report's
"Explained:" line: OUT-TAX 3609.93 vs 3609.92, Rounding), then the 60-second demo in Edge: 1/3, 2/3, 3/3, 16/16 with seed 318
(5.8 s of clicks). Total 197 s. Certificate and `reproduce` were not tested: T1.2 was cut.

## Freeze candidate (m3, 12:23-12:29 UTC, version 1.3.0)
check_rules 22 pass, 1 warn (the write-up questions); pytest **456 passed**; ui_check **156 of 156**; `node --check` OK.

m3 NIST (12:29-12:34): 325 of 366, every module unchanged.

## Freeze (12:36 UTC, `d377e23`)
Self-review of the whole diff against master (80 files, about 5,800 added lines): no deleted file, no TODO, no secret or token
pattern, no absolute path, no user name (three hits were the word "preparing"), one `float(` (the allowed one in
`seance/format_lab.py`), no external URL in either page. Version 1.3.0, CHANGELOG [1.3.0], `continue-on-error` removed from the
browser job. Pushed. CI on `d377e23`: test and browser jobs passed.

## After the freeze: assets (from 12:37 UTC)
- Payroll mutation numbers re-measured for the narration (CLI, throwaway copy): 12 mutants, 10 caught; `fill-gaps` closed the
  constant 1500 to 1501 (COBOL line 45) with a new saved set and called `<=` to `<` (COBOL line 43) likely equivalent after 4
  edge inputs.
- `scripts/record_demo.py` rewritten for the merged UI: Repair Replay cold open, the claim card, a drop, the loan float port
  restless and explained, Séance's translation matched, payroll mutation testing and Generate Missing Tests, the real `.kiro`
  files on a card, outro. `--voice`, `--no-voice`, a Windows-voice fallback, `.srt` and narration text, a contact sheet,
  volumedetect, and a stop if a page shows the user name or home folder. Fails above 2:55.
- Takes: 1 failed (Playwright's own ffmpeg was not installed: `python -m playwright install ffmpeg`); 2 and 3 stopped (too
  long); 4 to 13 ran over 2:55 or failed: compiling the samples with `seance record` added saved sets; the payroll mutation
  test and gap search take minutes while the video encodes; a click on Run Saved Tests Only sometimes landed during a re-render.
  Fixed by running the payroll mutation test and gap search on the same server before recording (the scene shows those real
  results) and by retrying the click. 14 (139 s) and 15 (152 s) were complete, but a screenshot taken during recording froze
  later frames, so a caption stayed on screen 14 s too long; tested on a plain page, then the screenshots were taken out of the
  recorder. 16 (149 s) and 18 (156 s): the receipt caption stayed on the payroll page; fixed. 17: a check click was lost (235 s).
  19 and 20 stopped by the new on-screen check (a "repaint" helper broke Repair Replay; removed). **21: 156.9 s, kept.**
- Take 21 checked: one frame a second of the caption area against the narration timings (all within about a second), full
  frames of every scene, first and last frame, volume (mean -20.5 dB, max -2.7 dB). I cannot listen to the audio.
- Screenshots (15:05 UTC), 1500x1000, from a separate throwaway copy: thumbnail, Repair Replay (1/3), restless with its
  explanation, matched with the receipt, the mutation table, the dashboard. Two of them are now at the top of the README.
- Written: `docs/hackathon/DEVPOST.md`, `BLOG_DRAFT.md`, `SOCIAL_DRAFT.md`, the checklist, the write-up's claim list,
  `docs/RELEASE_NOTES.md`, `docs/FINAL_PASS_REPORT.md`.

## Assets pushed (15:12 UTC, `59b1622`)
After the asset edits: pytest 456 passed, check_rules 22 pass 1 warn, `node --check` OK. CI on `59b1622`: test and browser
jobs passed. A release zip built from it with `git archive` was unpacked into an empty folder with its own venv: `seance
--version` 1.3.0, `doctor` 8 ok, the loan float port restless with 3 "Explained:" lines, and 39 tests (release, explain,
offline, SYSTEM guard) passed. The zip holds `LICENSE` and `.kiro/`, and no `tools/`, `.venv`, `build/` or review folders.

## After the assets (from 15:21 UTC)
- `4be97cf` pushed; CI passed (test and browser jobs, finished 15:26 UTC).
- 15:29 UTC: a PowerShell started for a CI check failed with a Windows "Unknown Hard Error" popup while the machine was low
  on virtual memory. Nothing in the repository changed.
- check_rules re-run: 22 pass, 1 warn (six bracketed questions in the write-up). The report said five; corrected, together
  with the CI list, the commit count and the release zip's smoke test.

## Release and video polish (from 16:20 UTC, at the owner's request)
- `docs/RELEASE_NOTES.md` also said five write-up questions; corrected to six (`eb0e0a0`). CI passed on it.
- `master` fast-forwarded from `abcdf9a` to `eb0e0a0` (28 commits; no merge commit, no force). CI passed on `master`.
  `tests/test_release.py` (13 passed) and the checksum file were checked, then `v1.3.0` was tagged on `eb0e0a0` and the
  GitHub release "Séance 1.3.0" published with `seance-1.3.0.zip` and its `.sha256`. GitHub's digest of the uploaded zip
  matches the local SHA-256.
- The repository's website and topics were not set: the account on this machine has push access, not admin.
- Video: take 21 was reviewed frame by frame. About 20 s showed a "Running both programs" spinner, and the results the
  narration names filled a small part of a dense 1920x1080 page. `scripts/polish_demo.py` cuts to close-ups of the five
  results (the same frames, cropped and scaled), takes out 6.4 s of spinner in two silent places, and raises the audio from
  -19.2 to -14.5 LUFS. Result: 150.5 s (2:31). At the owner's request, only that video was kept: take 21, the earlier takes and the side
  files (captions, narration text, contact sheet) were then deleted.

## Next (owner)
The release zip and its `.sha256` are rebuilt from the last commit of `final-submission` into `build/release/` (not in git).
Then the list in `docs/FINAL_PASS_REPORT.md`: watch the video, upload it as Public, merge, release, Devpost, submit before
21:00 UTC.
