# Security

## What Séance does that matters for security

Séance compiles and runs the COBOL you give it, and runs Python it generates or that you write. Treat it like a local
development server: it is for code you trust, on your own machine.

- The app listens on `127.0.0.1` only, and answers only requests addressed to `127.0.0.1`, `localhost` or `::1`. That
  blocks DNS rebinding, where a web page tries to reach a local server through a name it controls.
- Every request that changes anything must be JSON and carry a random token created when the app starts. Only the page
  the app serves knows it, so another web site cannot drive the app from your browser.
- Programs run in a temporary folder with a time limit. They are not sandboxed beyond that: a program can read and
  write anything your user account can.
- COBOL that CALLs `SYSTEM`, or a routine that changes files or folders (`CBL_DELETE_FILE`, `C$COPY` and the others listed
  in `RISKY_CALLS` in `seance/recorder.py`), is refused before it is compiled. `SEANCE_ALLOW_SYSTEM_CALLS=1` allows it for
  source you trust. A CALL through a data name (`CALL WS-NAME`) cannot be seen in advance, and ordinary file statements can
  still read and write files, so this is a guard, not a sandbox.
- Uploaded files and sources have size limits (200 KB of source, 5,000 records per data file).
- The page makes no requests to other hosts. Séance sends nothing anywhere and has no telemetry. The app makes no outbound
  connection: `tests/test_offline.py` blocks every non-loopback connection in the app process and runs the main routes and
  Repair Replay. (Release 1.3.0 removed the optional OpenAI and Claude review that 1.2.17 added.)
- `seance setup` downloads one file, the GnuCOBOL 3.1.2 build, from its GitHub release, and refuses it unless its
  SHA-256 matches the value fixed in `seance/toolchain.py`.
- The MCP server talks over standard input and output, or over HTTP at `/mcp` on the app (and on 127.0.0.1:8765 with
  `seance mcp --http`). Over HTTP it answers only requests addressed to this machine; the app's `/mcp` refuses requests
  made by a web page on any other address, and the standalone server refuses every request made by a web page. Any
  program running under your account can call it, exactly as it could start the stdio server. In the Kiro settings
  Séance writes, only the tools that read are approved in advance; Kiro asks before the others. `docs/MCP.md` has more.

## Reporting a problem

Please report security problems privately to the maintainers rather than in a public issue, with the steps to reproduce
it and the output of `python -m seance doctor --json`. You will get an answer within a week.

## Supported versions

Only the latest release receives fixes.
