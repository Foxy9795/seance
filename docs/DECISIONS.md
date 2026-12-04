# Decisions for the final pass (1.3.0)

Each decision says what was decided, why, and how it was checked.

## D1. Static pages: two files, one rule
Kept `web/index.html` (the COBOL workspace) and `web/lab.html` (Proof Lab). The server folds Proof Lab into the same shell at
request time (`tests/test_lab_api.py::test_lab_page` checks that `/` and `/lab` serve the same document and that no template
placeholder is left), so folding the files by hand is not trivial and was not done.
The three places say the same thing: `.kiro/steering/product.md` ("static HTML for the COBOL workspace and Proof Lab, with
vanilla JS, local assets and no build step"), `scripts/check_rules.py` ("frontend: static HTML, vanilla JS, no build step", with
exactly these two files and no external URL), and the README.

## D2. Evidence Bench stays, in Proof Lab only
Evidence Bench (JSON, YAML and TOML conversions, Kubernetes to Compose) is not COBOL. It stays because its tests pass
(`test_format_lab.py`, `test_compose_lab.py`, `test_lab_evidence.py`, `test_lab_api.py`, all in the 450-test run) and it lives on
the Proof Lab page, not on the dashboard. It is not in the headline and not in the video.

## D3. The optional OpenAI and Claude review is removed
The brief allowed it only if all of these could be shown: off by default, explicit confirmation, a user-supplied key, the key
never logged or stored, the user sees exactly what is sent, the review cannot change or run code, and a test proves the app
works with the network blocked. The confirmation dialog showed the source and the converted artifact, but not the instructions
and model setting that were also in the request, and there was no network-blocking test. It also had to stay out of the video
(third-party trademarks). So it was removed: `seance/model_review.py`, its route, its panel and dialog in `web/lab.html`, its
tests and its ui_check steps. `tests/test_offline.py` now blocks every non-loopback connection in the app process and runs the
main routes and Repair Replay (real COBOL); a test checks that the guard really blocks the internet. A ui_check step checks that
Proof Lab has no review controls. The README says nothing leaves the computer, and names the two downloads a person starts
(`seance setup`, the NIST fetch).

## D4. Demo entry: not changed in this pass (deviation)
The brief asks for exactly one discreet entry, "Try the 60-second demo", that opens Repair Replay. The build has Help >
"Try a Demo" (and the same in Ctrl+K), a dialog that loads the loan or payroll demo, plus a Proof Lab link in the workbench
that holds Repair Replay. The home page shows no sample list (ui_check: "no word 'sample' on the home page"). Changing the
entry would rewrite several ui_check flows that use the demo dialog, and there was no time before the freeze. **Owner to
decide** whether the Help dialog counts as a sample picker.

## D5. MCP tools: 14, unchanged
No MCP tool was added (the certificate, T1.2, was cut). `check_rules.py` counts 14 tools. `.kiro/settings/mcp.json` is
unchanged from master: 7 tools are auto-approved and none of them writes a file.

## D6. Version 1.3.0
The final release is 1.3.0 (`seance/__init__.py`, CHANGELOG).
