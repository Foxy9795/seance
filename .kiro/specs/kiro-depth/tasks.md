# Kiro depth: tasks

Status is checked against the repository. `[x]` means the file exists and a check reads it; "not verified in Kiro" means nobody
has seen it run inside Kiro yet.

- [x] K1 `.kiro/agents/cobol-migrator.md` in the documented Markdown agent format: steering as resources, the `seance` MCP
      server, writes allowed only in `migrated/**` and denied in `legacy/**` and `fixtures/**` (not verified in Kiro)
- [x] K1 The loop in its prompt: describe, draft or refactor, `verify_migration`, read the "Explained:" line, fix, repeat, then
      measure test strength
- [x] K2 `.kiro/hooks/reverify-after-task.json`, made with Kiro's hook tool: on `PostTaskExec`, re-check every program and report
      the restless ones with their explained difference (not verified in Kiro)
- [x] K3 `docs/hackathon/KIRO_RUN.md`: the exact prompt and what to show, marked "not verified in Kiro"
- [ ] A recorded real run of the agent and the hook (owner, in Kiro)
