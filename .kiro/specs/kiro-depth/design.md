# Kiro depth: design

## Agent: `.kiro/agents/cobol-migrator.md`
Markdown with YAML front matter (the body is the system prompt), as the configuration reference describes for IDE 1.0 and CLI V3.
- `tools: ["read", "write", "shell", "@seance"]` and `includeMcpJson: true`, so the agent sees the `seance` server from
  `.kiro/settings/mcp.json`, where only read-only tools are auto-approved.
- `resources`: the two steering files, loaded at start.
- `permissions.rules`: `fs_write` allowed in `migrated/**`, denied in `legacy/**` and `fixtures/**` (deny wins over any allow);
  shell allowed only for `python -m seance ...`.
- The prompt states the loop and the rules the steering already sets (Decimal for money, the COBOL is the judge).

## Hook: `.kiro/hooks/reverify-after-task.json`
Created with Kiro's own hook tool (`createHook`) in this session. Trigger `PostTaskExec` (after a spec task is set to
completed), action `agent`: a prompt that asks Kiro to run `python -m seance check-all --rounds 10` and report every restless
program with its "Explained:" line. An agent action is used because the output of a command action on `PostTaskExec` is not
passed to the model.

Rejected: a `Stop` hook that blocks the end of every turn while a program is restless. It would run the whole check on every
turn, which is slow for a workspace with several programs.

## Run script: `docs/hackathon/KIRO_RUN.md`
The owner loads the payroll demo, switches to `cobol-migrator`, and asks it to fix the deliberately wrong float port. The page
lists what to show on screen and says plainly that nothing in it has been run yet.
