# A short real Kiro run for the video

**Status: not verified in Kiro.** The `cobol-migrator` agent (`.kiro/agents/cobol-migrator.md`) and the
`reverify-after-task` hook (`.kiro/hooks/reverify-after-task.json`) were written for this pass from the Kiro documentation and
have not been seen running. Record this run only if it works as described, and keep the clip as it happened.

## Before you record
1. `python -m seance samples load payroll` (it adds `payroll` and the deliberately wrong float port `payroll_naive`).
2. Copy the float port over the Python under test: `copy migrated\payroll_naive.py migrated\payroll.py` (the sample's own
   `migrated/payroll.py` is restored with `python -m seance samples remove` and `samples load payroll`).
3. Open the repository in Kiro. Check that the `seance` MCP server is connected (Kiro panel, MCP servers).
4. Select the agent `cobol-migrator` in the chat.

## The prompt
> Migrate payroll. The Python in migrated/payroll.py is a first draft. Verify it against the real COBOL, read the explained
> difference, fix the Python, and repeat until Spirit matched. Then measure test strength.

## What to show (about 30 seconds of the clip)
- `verify_migration` returning "Spirit restless" and its "Explained:" line (field, PIC, bytes, cause).
- Kiro changing float arithmetic to `Decimal` in `migrated/payroll.py`.
- The next `verify_migration` returning "Spirit matched".
- If the agent tries to write to `legacy/` or `fixtures/`, the refusal (the agent's permissions deny it).

## After
Put back the sample: `python -m seance samples remove` then `python -m seance samples load payroll`.
If anything above did not happen as written, say so in `KIRO_WRITEUP.md` instead of showing it.
