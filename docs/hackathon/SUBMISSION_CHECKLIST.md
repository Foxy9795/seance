# Kiroween 2026: submission checklist
Dates (Pacific Time): submissions close **December 4, 2026, 2:00 pm**; Kiro credit requests by December 1, 12:00 pm; credits must be redeemed by December 4.
No extensions and no late submissions.

## In the repository (checked)
| Rule | Status | Evidence |
| --- | --- | --- |
| Built with Kiro; category | Done | Category **Resurrection**. Kiro IDE; three specs, two steering files, two hooks, a custom agent and MCP settings in `.kiro/`. |
| Newly created during the Submission Period (from Oct 30) | Done | First commit 2026-11-18 (`git log --reverse`). Nothing pre-dates it. |
| Disclose any pre-existing code or work | Done | `THIRD_PARTY.md`: three CC-BY-4.0 course programs (credited in `SOURCE.md`), tools that are downloaded and not stored. |
| Public GitHub repo with an open source licence | Done | `LICENSE` (MIT) is at the root and GitHub reports it as MIT. `master` was fast-forwarded to the tested `final-submission` and tagged `v1.3.0`; the release has the zip and its `.sha256`. |
| `/.kiro` at the root, not ignored | Done | `.kiro/specs`, `.kiro/steering`, `.kiro/hooks`, `.kiro/agents`, `.kiro/settings`. `.gitignore` does not mention it (check_rules checks). |
| Source, assets and instructions to run | Done | `README.md` (setup, `seance serve`), `scripts/setup.ps1`, `seance doctor`. |
| Works as depicted | Done | README and the write-up describe the current page. `python scripts/ui_check.py` drives it in Edge (156 checks, also in CI). A fresh clone was set up and ran the 60-second demo on 2026-12-04. |
| Nothing personal in what is published | Needs review | The final-pass diff was scanned for local paths, the user name, keys and tokens: none. The recorder and the screenshot script stop if a page shows the user name or home folder. Watch the video once yourself. |
| No third-party trademarks or music in the video | Needs review | The OpenAI and Claude review was removed from the build. The video has no music and no logos; it names GnuCOBOL and Kiro in words. Check the contact sheet next to the video. |
| Language | Done | Everything is in English. |
| Tests that prove it | Done | `python -m pytest -q` (456), NIST harness 325 of 366 and `docs/STRESS_NIST.md`, `python scripts/check_rules.py` (22 pass, 1 warn: the write-up questions). |

## Only you can do these
1. **Repository About** (needs the owner account; the merge, tag and release are done): website = the release page, topics
   cobol, python, migration, gnucobol, kiro, kiroween.
2. **Video** (under 3 minutes, **public** on YouTube): `Desktop\seance-demo-final.mp4`, made by `scripts/record_demo.py` and
   `scripts/polish_demo.py`; its captions (`.srt`, upload them to YouTube too) and narration text are next to it.
3. **Devpost form** (kiroween.devpost.com): category *Resurrection*; the GitHub URL; the YouTube URL; the text description (use "What Séance is"
   and "What it does today" from `KIRO_WRITEUP.md`); the Kiro write-up (answer the bracketed questions in `KIRO_WRITEUP.md` first).
4. **Functional application**: the app runs on the judge's machine from the repository (Windows first). Put the setup in the
   "testing instructions" field: the text in `docs/hackathon/DEVPOST.md` (three-line quick start, then Proof Lab, Repair Replay). No login is needed.
   The working demo URL is the release page: there is no hosted app on purpose, because Séance runs the COBOL it is given.
5. **Kiro credits** (optional): request through the Credit Request Form by Dec 1, 12:00 pm PT; redeem by Dec 4.
6. **Bonus prizes you can still enter**
   - *Bonus Blog Prize*: publish a public post about Kiro and the build on a third-party blog during the Submission Period; it must say it was
     written as part of the Kiroween 2026 hackathon; paste the URL in the form.
   - *Social Blitz*: a public post that **starts with** `#KiroweenHackathon26`, with your favourite thing about Kiro and how it changed your approach;
     paste the link in the form.
   - *Best Ghost of Kiroween Past*: only if you registered for Kiroween 2025.
   - *Best Startup* and *Best Student*: only with the founder and student details the rules ask for.
   - *Best Kiro Crew App*: only if you built one in Kiro Crew, in its own repo, during the period.
7. **Verify the team**: up to 3 people; one Representative enters the submission.

## Things judges may notice
- A second AI agent (Antigravity) reviewed the work; the write-up and `THIRD_PARTY.md` say so, and say the fixes were made with Kiro.
- The rules say insufficient use of Kiro can disqualify: the write-up should say what Kiro actually did, in your words (spec, steering, hook, MCP, PBT).
- Do not delete `.kiro/`, and do not rename `LICENSE`.
