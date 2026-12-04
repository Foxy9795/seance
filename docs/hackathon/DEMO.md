# Demo video (2:37)

`python scripts/record_demo.py` records it on a throwaway copy of the project and writes, by default to the Desktop:
`seance-demo-final.mp4` (1920x1080, H.264 and AAC), `seance-demo-final.srt` (captions), `seance-demo-final-narration.txt`
(the narration with timings) and `seance-demo-final-contact.png` (a frame every 5 seconds). It stops without saving if the
video would run over 2:55, if a result the narration names does not appear on screen, or if a page shows the user name or home
folder. `--no-voice` makes a silent take so you can record your own voice from the narration text; `--voice NAME` picks
another edge-tts voice; if edge-tts fails, the Windows voice is used with a warning.

The take of 2026-12-04 (156.9 s, voice en-US-AvaMultilingualNeural) runs like this. Every number in it was measured.

| Time | Screen | Narration (short) |
| --- | --- | --- |
| 0:00 | Proof Lab, Repair Replay | A Python port of a COBOL loan program looks right; the real COBOL runs beside it on three loans |
| 0:10 | Live score 1/3 | One of three; the port is wrong in two places |
| 0:15 | Rounding repair on, 2/3 | Round the payment to cents, the way COBOL does |
| 0:22 | Error-status repair on, 3/3 | Three of three |
| 0:28 | 16 fresh cases, seed 318: 16/16 | Not tuned to three examples |
| 0:34 | Card: "Others translate COBOL. Séance proves it." | 325 of 366 NIST programs match |
| 0:45 | Workspace: a COBOL file dropped, the import summary | Drag and drop; compile, translate, count |
| 0:55 | LOAN, the hand-written float port, Run Saved Tests Only | Every record the real COBOL answered, every byte |
| 1:14 | Spirit restless, explained | Field, PIC, bytes; OUT-INTEREST has one digit too many for its field |
| 1:30 | Séance's translation, Spirit matched | Every byte the same |
| 1:46 | The receipt line | Hashes of the COBOL, the Python and the test data |
| 1:58 | PAYROLL, mutation testing | 12 planted bugs, 10 caught |
| 2:08 | Generate Missing Tests | One closed by a new test, one never changes the output |
| 2:19 | Card: the real `.kiro` files | Specs, steering, two hooks, the agent, the MCP server |
| 2:29 | Outro card | Open source, MIT; github.com/Foxy9795/seance |

How the take was made, so it can be repeated: the payroll mutation test and gap search run on the same server before the
recording starts (they take minutes while a video is encoding), and the payroll scene shows those real results. The loan
checks run live, on the saved sets only. The "Kiro" scene shows the repository's real files; it is not a recorded Kiro session.
To add one, follow `KIRO_RUN.md` and insert the clip only if it worked as written.
