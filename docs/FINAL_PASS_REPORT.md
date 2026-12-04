# Final pass report: Séance 1.3.0

Branch `final-submission`, frozen at `d377e23` (2026-12-04 12:36 UTC; the freeze deadline was 14:00 UTC). Later commits change
only docs, the video tooling and screenshots. Times are UTC. Everything here was run and seen on this machine unless it says
otherwise. The full timeline is in `docs/FINAL_PASS_LOG.md`.

## Environment
Windows 11 (NT 10.0.22631), Python 3.12.10, **GnuCOBOL `cobc (GnuCOBOL) 3.1.2.0`** (bundled by `seance setup`, SHA-256 matched),
Microsoft Edge 158.0.4370.45 through Playwright, axe-core 4.14.1, Node 19.6.1 (only for `node --check`).

## Branches and measured results
| Branch | Head | pytest | ui_check | check_rules | NIST |
| --- | --- | --- | --- | --- | --- |
| master (v1.2.13) | `abcdf9a` | 275 passed | 32 of 32 only with `cobc` on PATH | 20 of 20 | 325 of 366 |
| takeover | `ac13fa1` | 284 passed | 51 of 51 | 21 of 21 | 325 of 366 |
| seance-unified-v1.2.20 | `714cd32` | 441 passed | fails (no `cobc` for its test server); 126 of 132 with `cobc` on PATH | 19 pass, 1 warn | 325 of 366 |
| **final-submission (1.3.0)** | `d377e23` | **456 passed** | **156 of 156** | **22 pass, 1 warn** | **325 of 366** |

NIST per module, identical on all four: NC 77, SM 13, IC 17, SQ 80, RL 21, IX 24, ST 20, SG 13, OB 3, IF 43, RW 0, DB 14.
The one check_rules warning is the six bracketed questions in the write-up, which only the owner can answer.
CI (GitHub Actions, Windows): `test` and `browser` jobs passed on `13335f2`, `4fc7d88`, the freeze commit `d377e23`, and the
docs commits `59b1622`, `4be97cf`, `635ea46` and `eb0e0a0`.

Release (done at the owner's request, 16:41 UTC): `master` was fast-forwarded from `abcdf9a` to `eb0e0a0` (28 commits),
CI passed on it, and `v1.3.0` was tagged there. The GitHub release "Séance 1.3.0" has `seance-1.3.0.zip` (built with
`git archive` from `eb0e0a0`; GitHub's digest of the upload matches the local SHA-256) and its `.sha256`. The zip from
`59b1622` was unpacked into an empty folder with its own virtual environment: `seance --version` 1.3.0, `doctor` 8 ok, the
loan float port restless with 3 "Explained:" lines, and 39 tests passed; later commits change only docs. After the tag,
`master` also has the video polish script and these docs (see the Video section).

## Conflicts (merge of takeover into unified) and how they were resolved
Seven files, as predicted. `seance/doctor.py`: takeover's skip text, unified's ok text. `seance/samples.py` and
`SUBMISSION_CHECKLIST.md`: unified's text. `KIRO_WRITEUP.md`: unified's text with takeover's "filled from repo evidence" notes.
`CHANGELOG.md`: both histories, takeover's block on top (now 1.3.0). `scripts/ui_check.py`: both sides' checks; takeover's
GnuCOBOL fix for the throwaway server on unified's free port. `web/index.html` [MAX]: three hunks (unified's header, test-set
panel and settings rows; takeover's brand-link name and `h2` group headings); the other 12 takeover page changes auto-merged and
a script confirmed each. After the merge, ui_check found 5 axe failures (the search button's label), fixed in `13335f2`.

## Decisions (details in `docs/DECISIONS.md`)
- D1 two static pages, `web/index.html` and `web/lab.html`; the steering, `check_rules.py` and the README say the same thing.
- D2 Evidence Bench stays, inside Proof Lab only, out of the headline and the video.
- D3 the OpenAI/Claude review is **removed**; `tests/test_offline.py` proves the app works with the network blocked.
- D4 the demo entry was **not changed** (deviation): Help > Try a Demo still offers the loan and payroll demos. Owner to decide.
- D5 14 MCP tools, unchanged; 7 read-only tools approved in advance.
- D6 version 1.3.0.

## Features
| Item | Status | Notes |
| --- | --- | --- |
| Integration | DONE | merge, all checks green, CI green |
| T1.1 explain differences in COBOL terms | DONE | 8 classes; Check tab, JSON/Markdown reports, MCP `verify_migration`, Repair Replay. 15 tests. The brief's 40149.20 example was not seen in these runs; measured examples are in the log. |
| T1.2 certificate and `reproduce` | CUT | time: the pass started 14 hours behind schedule |
| T1.3 Kiro depth | DONE, not verified in Kiro | agent, second hook (made with Kiro's hook tool), `KIRO_RUN.md`, two new specs |
| T1.4 judge's path | DONE | README top, release notes, release zip (see hand-off) |
| T1.5 quality gates | DONE | axe (no serious or critical findings in the tested views), keyboard-only Repair Replay and Check, contrast on both results, reduced motion, 1920/1366/1024 px |
| T2.1 to T2.5 | CUT | time; the release page is the working-demo URL |
| T3.x (GLOBAL and others) | CUT | time |

## What was NOT tested
- The agent and both hooks inside Kiro (no one has seen them run).
- Linux and macOS; any screen reader; 390 px phones beyond unified's own phone checks.
- Contrast of hover, focus and SVG text (the check covers text at rest).
- The certificate and `reproduce` (not built).
- The release zip on a second machine.
- The video's audio: I checked the captions against the frames and measured the loudness, but I cannot listen. Watch it once
  with sound.

## Claims the owner must confirm
The seven items at the end of `docs/hackathon/KIRO_WRITEUP.md` (clients used, the spec's effect, the rule that changed the most,
whether the hooks fired, the payroll example, the review loop and Antigravity, the agent and hook in Kiro). Also: whether the
Help > Try a Demo dialog counts as a sample picker (D4), and the edge-tts voice (see the video section).

## Video
`Desktop\seance-demo-final.mp4` on this machine: **150.5 s (2:31)**, 1920x1080 H.264 at 30 fps with AAC stereo audio, 10.6 MB,
voice en-US-AvaMultilingualNeural (edge-tts), loudness -14.5 LUFS, peak -4.4 dBFS. Next to it: `.srt` captions, the narration
text with timings, and a contact sheet. The scene list is in `docs/hackathon/DEMO.md`.

It is take 21 after `scripts/polish_demo.py` (from 16:45 UTC): five close-ups of the results (the same frames cropped and
scaled back to 1920x1080, 1.3 to 1.8 times larger), 6.4 s of a running-check spinner cut in two places where nobody speaks,
loudness raised from -19.2 to -14.5 LUFS (YouTube plays at about -14 and does not raise quiet videos), and a fade in and out.
Nothing on screen was added or changed. Take 21 itself (156.9 s, 2:37) was deleted afterwards at the owner's request;
earlier good takes are kept in `Desktop\seance-demo-take14`, `-take15`, `-take16`, `-take18`.

Checked on take 21: duration; the first frame is the Proof Lab page, not an unsized window; the last frame is the outro card;
one frame a second of the caption area against the narration timings (every caption starts within about a second of its
narration); full frames of each scene; no user name or path on screen (the recorder also stops if a page shows them); no
music; no third-party logo (the only names on screen are in words: GnuCOBOL, Kiro, NIST). Checked after the polish: the
duration, the contact sheet, two close-up frames at full size (no line of the explanation or of Repair Replay is cut), the
loudness, and that both cuts fall between narration lines, so no word is cut; the .srt times move with the cuts.
Not checked: I cannot listen to audio, so the voice itself is unverified beyond the levels. Watch it once with sound.
How it was made: 21 takes. Takes that ran long or failed taught three things now built into the script: the payroll mutation
test and gap search take minutes while the video encodes, so they run on the same server before recording and the scene shows
their real results; a screenshot during recording froze later frames, so the screenshots are taken separately; and every
result the narration names must appear on screen, or the take stops without saving.
Not in the video: a real Kiro session (none was recorded), the certificate (not built), Evidence Bench and any provider name.

## Owner's manual list (in order, before 2026-12-04 21:00 UTC / 13:00 PT)
The merge to `master`, the `v1.3.0` tag and the GitHub release are done (see above).
1. Watch the video once with sound. Upload it to YouTube as **Public** (unlisted is rejected), with the `.srt` as its
   captions. The narration is edge-tts, an unofficial client for Microsoft Edge's read-aloud voices; its terms for
   publishing are unclear. If you prefer, record your own voice from the narration text (`python scripts/record_demo.py
   --no-voice` makes a silent take with timings; then run `scripts/polish_demo.py` with times set for that take).
2. Repository About, from the owner account (the account on this machine can push but is not an admin): website = the
   release page, topics (cobol, python, migration, gnucobol, kiro, kiroween). The description and the MIT licence already show.
3. Devpost: paste from `docs/hackathon/DEVPOST.md` after answering the bracketed questions in `KIRO_WRITEUP.md`.
4. Optional bonus posts: `BLOG_DRAFT.md` and `SOCIAL_DRAFT.md`, rewritten in your own words and published during the period.
5. Submit before 13:00 PT.
