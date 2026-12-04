# Kiro depth: requirements

Séance is built to be driven by Kiro. This feature gives Kiro a migration agent with the right limits and a second hook,
and a script the owner can follow for a real on-screen run.

## K1. A migration agent
- The repository SHALL hold a custom agent `cobol-migrator` in `.kiro/agents/`, in the documented agent format
  (kiro.dev, custom agents configuration reference, read on 2026-12-04).
- The agent SHALL load both steering files and the Séance MCP server.
- WHEN asked to migrate a program THEN the agent SHALL loop: describe the program, draft or refactor the Python, run
  `verify_migration`, read the explained difference, fix the Python, and repeat until "Spirit matched"; then measure test strength.
- The agent SHALL NOT be able to write to `legacy/` or `fixtures/`: the COBOL and the saved COBOL answers are the judge.

## K2. A second hook
- WHEN a spec task is completed THEN a hook SHALL ask Kiro to re-check every program in the workspace and report each one that is
  "Spirit restless", with its explained difference.
- The hook SHALL NOT edit fixtures or the COBOL.

## K3. An honest script for a real run
- `docs/hackathon/KIRO_RUN.md` SHALL give the owner the exact prompt for a short real run on screen and what to show.
- IF the agent or the hook has not been seen working in Kiro THEN the docs SHALL say "not verified in Kiro".
