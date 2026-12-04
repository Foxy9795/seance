"""End-to-end checks in Edge or Chromium, on a throwaway copy of the project with its own workspace.
    python scripts/ui_check.py
It never touches your workspace. Install Playwright and Edge or run playwright install chromium.
Set SEANCE_AXE_JS to a local copy of axe.min.js to report violations in tested views."""
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Error as PlaywrightError, sync_playwright

SRC = Path(__file__).resolve().parent.parent
AXE = os.environ.get("SEANCE_AXE_JS")
if AXE and not Path(AXE).is_file():
    raise SystemExit("SEANCE_AXE_JS must point to a local axe.min.js")
with socket.socket() as probe:
    probe.bind(("127.0.0.1", 0))
    PORT = probe.getsockname()[1]
URL = f"http://127.0.0.1:{PORT}"

# Text colour against its nearest opaque background, for every visible text node (WCAG AA: 4.5:1, or 3:1 for large text).
# Covers text at rest. It does not cover hover or focus states, SVG text (it uses fill) or gradients and images. Disabled controls
# are skipped because WCAG 1.4.3 sets no contrast requirement for inactive user interface components.
CONTRAST_JS = r"""() => {
  const parse = (s) => { const m = s.match(/rgba?\(([^)]+)\)/); if (!m) return null; const p = m[1].split(/[ ,\/]+/).filter(Boolean).map(Number); return { r: p[0], g: p[1], b: p[2], a: p.length > 3 ? p[3] : 1 }; };
  const over = (f, b) => ({ r: f.r * f.a + b.r * (1 - f.a), g: f.g * f.a + b.g * (1 - f.a), b: f.b * f.a + b.b * (1 - f.a), a: 1 });
  const lum = (c) => { const f = (v) => { v /= 255; return v <= 0.03928 ? v / 12.92 : Math.pow((v + 0.055) / 1.055, 2.4); }; return 0.2126 * f(c.r) + 0.7152 * f(c.g) + 0.0722 * f(c.b); };
  const ratio = (a, b) => { const x = lum(a), y = lum(b); return (Math.max(x, y) + 0.05) / (Math.min(x, y) + 0.05); };
  const bgOf = (el) => { const stack = []; let e = el; let image = false;
    while (e) { const cs = getComputedStyle(e); if (cs.backgroundImage && cs.backgroundImage !== 'none') image = true; const c = parse(cs.backgroundColor); if (c && c.a > 0) { stack.push(c); if (c.a === 1) break; } e = e.parentElement; }
    let base = { r: 255, g: 255, b: 255, a: 1 }; if (!stack.length || stack[stack.length - 1].a < 1) { const root = parse(getComputedStyle(document.documentElement).backgroundColor); if (root && root.a > 0) base = { ...root, a: 1 }; }
    let out = base; for (let i = stack.length - 1; i >= 0; i--) out = over(stack[i], out); return { c: out, image }; };
  const res = []; const seen = new Set(); let checked = 0, minr = 99, minel = '';
  const w = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
  while (w.nextNode()) { const n = w.currentNode; const t = n.textContent.trim(); if (!t) continue; const el = n.parentElement; if (!el || ['SCRIPT', 'STYLE', 'OPTION'].includes(el.tagName)) continue;
    const r = el.getBoundingClientRect(); if (r.width < 2 || r.height < 2) continue; const cs = getComputedStyle(el); if (cs.visibility === 'hidden' || cs.display === 'none' || +cs.opacity === 0) continue;
    let hid = false; for (let e = el; e; e = e.parentElement) { if (e.hidden || getComputedStyle(e).display === 'none' || getComputedStyle(e).visibility === 'hidden') { hid = true; break; } } if (hid) continue;
    if (el.closest(':disabled, [aria-disabled=true]')) continue;  // WCAG 1.4.3: text of an inactive control has no contrast requirement
    const fg0 = parse(cs.color); if (!fg0) continue; const bg = bgOf(el); const fg = over({ ...fg0, a: fg0.a * (+cs.opacity || 1) }, bg.c);
    const px = parseFloat(cs.fontSize); const bold = +cs.fontWeight >= 700; const large = px >= 24 || (px >= 18.66 && bold); const need = large ? 3 : 4.5; const cr = ratio(fg, bg.c); checked++; if (cr < minr) { minr = cr; minel = el.tagName.toLowerCase() + '.' + String(el.className).split(' ')[0] + ' ' + t.slice(0, 25); }
    if (cr < need) { const key = el.tagName + '.' + el.className + '|' + cs.color + '|' + cs.backgroundColor; if (seen.has(key)) continue; seen.add(key);
      res.push({ ratio: +cr.toFixed(2), need, text: t.slice(0, 40), el: el.tagName.toLowerCase() + (el.className ? '.' + String(el.className).split(' ')[0] : ''), fg: cs.color, image: bg.image, px }); } }
  return [res, { checked, minr: +minr.toFixed(2), minel }]; }"""


def program(name: str) -> bytes:
    """A small program that counts the records of a 10-byte record file (Windows line ends, on purpose)."""
    lines = ["       IDENTIFICATION DIVISION.", f"       PROGRAM-ID. {name}.", "       ENVIRONMENT DIVISION.", "       INPUT-OUTPUT SECTION.",
             "       FILE-CONTROL.", "           SELECT IN-FILE ASSIGN TO INFILE.", "       DATA DIVISION.", "       FILE SECTION.", "       FD IN-FILE.",
             "       01 REC PIC X(10).", "       WORKING-STORAGE SECTION.", "       01 N PIC 9(7) VALUE 0.", '       01 EOF PIC X VALUE "N".',
             "       PROCEDURE DIVISION.", "           OPEN INPUT IN-FILE.", '           PERFORM UNTIL EOF = "Y"',
             '               READ IN-FILE AT END MOVE "Y" TO EOF', "                   NOT AT END ADD 1 TO N", "               END-READ",
             "           END-PERFORM.", '           DISPLAY "RECORDS " N.', "           CLOSE IN-FILE.", "           STOP RUN."]
    return ("\r\n".join(lines) + "\r\n").encode()
T = Path(tempfile.mkdtemp(prefix="seance_ui_"))
for d in ("seance", "web"):
    shutil.copytree(SRC / d, T / d, ignore=shutil.ignore_patterns("__pycache__"))
for d in ("legacy", "migrated", "fixtures"):
    (T / d).mkdir()
(T / "migrated" / "__init__.py").write_text("")
(T / "samples").mkdir()
shutil.copy(SRC / "samples" / "catalog.json", T / "samples" / "catalog.json")
for name in ("loan", "payroll"):
    shutil.copytree(SRC / "samples" / name, T / "samples" / name)
for f in ("pyproject.toml",):
    if (SRC / f).exists():
        shutil.copy(SRC / f, T / f)
sys.path.insert(0, str(SRC))
from seance.recorder import cobol_env  # noqa: E402  the throwaway copy has no tools/, so hand it the repo's GnuCOBOL (bundled or on PATH)
env = dict(cobol_env(), PYTHONPATH=os.pathsep.join(filter(None, (str(T), os.environ.get("PYTHONPATH")))))
srv = subprocess.Popen([sys.executable, "-m", "seance", "serve", "--no-browser", "--port", str(PORT)], cwd=T, env=env,
                       stdout=subprocess.DEVNULL, stderr=open(T / "server.log", "w"))
results = []


def check(name, ok, detail=""):
    results.append((name, bool(ok), detail))
    print(("PASS " if ok else "FAIL ") + name + (f"  [{detail}]" if detail else ""), flush=True)


def save_shot(page, name):
    dest = os.environ.get("SEANCE_UI_SCREENSHOTS")
    if dest:
        folder = Path(dest)
        folder.mkdir(parents=True, exist_ok=True)
        page.screenshot(path=str(folder / name), animations="disabled")


def audit(page, name, scope=None):
    if not AXE:
        return
    page.emulate_media(reduced_motion="reduce")
    if not page.evaluate("Boolean(window.axe)"):
        page.add_script_tag(path=AXE)
    issues = page.evaluate("""async (scope) => {
        const options = { runOnly: { type: "tag", values: ["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"] } };
        const check = await axe.run(scope ? document.querySelector(scope) : document, options);
        return check.violations.map(v => ({rule: v.id, elements: v.nodes.map(n => n.target)}));
    }""", scope)
    print(f"AXE {name}: {json.dumps(issues)}", flush=True)
    if name in {"empty workspace", "demo dialog", "check tab, failed demo", "Settings", "documentation", "Proof Lab", "Proof Lab review", "Evidence Bench", "Repair Replay"}:
        check(f"no axe WCAG A/AA violations in {name}", not issues, issues or "")


def api(path):
    return json.load(urllib.request.urlopen(URL + path, timeout=30))


try:
    for _ in range(60):
        try:
            api("/api/about")
            break
        except Exception:
            if srv.poll() is not None:
                raise RuntimeError((T / "server.log").read_text(errors="replace"))
            time.sleep(0.5)
    else:
        raise RuntimeError("The throwaway Séance server did not start.")
    with sync_playwright() as p:
        try:
            b = p.chromium.launch(channel="msedge")
            print("Browser: Microsoft Edge", flush=True)
        except PlaywrightError as exc:
            if "not found" not in str(exc).lower() and "doesn't exist" not in str(exc).lower():
                raise
            b = p.chromium.launch()
            print("Browser: Playwright Chromium", flush=True)
        page = b.new_context(viewport={"width": 1360, "height": 900}).new_page()
        errors = []
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: errors.append(m.text) if m.type == "error"
                and not (m.location.get("url", "").endswith("/api/programs/gamma3/draft") and "409 (Conflict)" in m.text)
                else None)
        page.goto(URL)
        page.wait_for_selector("#addBtn")
        time.sleep(1)
        body = page.inner_text("body")
        adds = page.locator("button:visible", has_text="Add Program").count()
        check("one visible Add Program button", adds == 1, f"found {adds}")
        box = page.locator("#addBtn").bounding_box()
        check("the Add Program button sits at the top right (owner preference)", bool(box) and box["y"] < 120 and box["x"] + box["width"] > 1360 * 0.6, box)
        check("no word 'sample' on the home page", "sample" not in body.lower(), [w for w in body.split("\n") if "sample" in w.lower()][:2])
        check("empty workspace shows the import box with accepted types", "Drop your COBOL files here" in body and ".cbl" in body and ".cpy" in body)
        check("empty workspace shows the 5-step wizard", all(w in body for w in ("Import", "Analyze", "Translate", "Verify", "Export")))
        check("no wall of locked features, and no tutorial button on the empty page", "Requires a COBOL program" not in body and "What you can do" not in body and "Open the tutorial" not in body)
        check("no documentation wall on the home page", "Supported COBOL" not in body and "What it runs" not in body and "mcpServers" not in body)
        page.hover("#infoBtn")
        time.sleep(0.4)
        check("the info button is there, labelled, and explains the product on hover", page.locator("#infoBtn").is_visible() and "What is Séance?" in page.inner_text("#infoBtn") and page.locator("#infoTip").is_visible() and "What Séance does" in page.inner_text("#infoTip"))
        page.mouse.move(600, 600)
        audit(page, "empty workspace")
        page.locator("#tryDemo").focus()
        page.keyboard.press("Enter")
        popup = page.get_by_role("dialog", name="Try a Demo")
        popup.wait_for()
        check("demo has an accessible name and focuses its first action",
              page.evaluate("document.activeElement.id") == "demoLoan")
        for key in ("Shift+Tab", "Tab", "Tab"):
            page.keyboard.press(key)
        check("keyboard stays in the demo dialog", popup.evaluate("(d) => d.contains(document.activeElement)"))
        audit(page, "demo dialog", "#demoDlg")
        page.keyboard.press("Escape")
        popup.wait_for(state="hidden")
        check("Escape closes the demo and returns focus", page.evaluate("document.activeElement.id") == "tryDemo")
        check("just opening the demo does not add files", not api("/api/programs")["programs"])


        # Proof Lab is separate from the user's COBOL workspace.
        lab = b.new_context(viewport={"width": 1360, "height": 900}, accept_downloads=True).new_page()
        lab_errors = []
        lab.on("pageerror", lambda e: lab_errors.append(str(e)))
        lab.goto(URL)
        lab.evaluate("window.unifiedPageMarker = 881")
        lab.locator("#proofLab").click()
        lab.wait_for_url("**/#/lab")
        check("Proof Lab is reachable from the workbench", lab.locator("#title").inner_text() == "Proof Lab")
        check("Proof Lab uses the same workspace shell without a reload or iframe",
              lab.evaluate("window.unifiedPageMarker") == 881 and lab.locator(".top .brand").is_visible()
              and lab.locator("#main").count() == 1 and not lab.locator("iframe").count())
        lab.locator("#source").fill('{"draft":7}')
        lab.locator(".top .brand").click()
        lab.wait_for_url("**/#/")
        lab.locator("#proofLab").click()
        lab.wait_for_url("**/#/lab")
        check("switching to the workspace and back preserves the lab draft",
              lab.locator("#source").input_value() == '{"draft":7}' and lab.evaluate("window.unifiedPageMarker") == 881)
        lab.goto(URL + "/lab#repair")
        lab.wait_for_url("**/#/lab/repair")
        lab.wait_for_selector("#vLab", state="visible")
        check("the old repair bookmark opens inside the unified shell",
              lab.locator("#repair-title").is_visible() and lab.locator(".top .brand").is_visible())
        lab.locator("#proofLab").click()
        lab.wait_for_url("**/#/lab")

        lab.locator("#hero-run").click()
        lab.wait_for_selector("#receipt")
        challenge = lab.locator("#challenge-status").inner_text()
        check("live three-way challenge separates matching and failing cases", "First draft: 1/3" in challenge and "Séance port: 3/3" in challenge, challenge)
        rounding = lab.locator("#scores .case").nth(1)
        check("rounding mismatch shows a one-cent difference and highlights the bytes", rounding.locator("mark").count() > 0
              and "$0.01 monthly payment" in rounding.inner_text() and "$0.02 monthly payment" in rounding.inner_text())
        with lab.expect_download() as receipt:
            lab.locator("#receipt").click()
        evidence = json.loads(receipt.value.path().read_text(encoding="utf-8"))
        check("downloaded receipt has all three cases and code hashes", len(evidence["rows"]) == 3 and len(evidence["source_hashes"]) == 5)
        audit(lab, "Proof Lab")
        save_shot(lab, "proof-lab-challenge.png")
        lab.locator("#hero-repair").click()
        lab.wait_for_url("**/#/lab/repair")
        check("Repair Replay can be opened from the lab hero", lab.locator("#repair-title").is_visible())
        lab.locator("#repair-run").click()
        lab.wait_for_function("document.querySelector('#repair-score').textContent.startsWith('1/3')")
        check("initial score is based on two real divergences", lab.locator("#repair-rows .bad").count() == 2)
        lab.locator("#repair-filter").check()
        check("mismatch filter keeps both failures but hides the passing control", lab.locator("#repair-rows article").count() == 2)
        lab.locator("#repair-rounding").check()
        check("changing a repair removes stale evidence", lab.locator("#repair-proof").is_hidden())
        lab.locator("#repair-run").click()
        lab.wait_for_function("document.querySelector('#repair-score').textContent.startsWith('2/3')")
        check("rounding repair closes only the rounding mismatch",
              "Zero term" in lab.locator("#repair-rows article").filter(has=lab.locator(".bad")).inner_text())
        lab.locator("#repair-status").check()
        lab.locator("#repair-run").click()
        lab.wait_for_function("document.querySelector('#repair-score').textContent.startsWith('3/3')")
        audit(lab, "Repair Replay", "#repair")
        lab.locator("#repair-seed").fill("318")
        lab.locator("#repair-fresh").click()
        lab.wait_for_function("document.querySelector('#repair-score').textContent.startsWith('16/16')")
        check("seeded run verifies sixteen fresh cases", "seed 318" in lab.locator("#repair-score").inner_text())
        # keyboard only: reach the run button with Tab, press Enter, and the score comes back
        lab.locator("#repair-seed").focus()
        for _ in range(12):
            if lab.evaluate("document.activeElement && document.activeElement.id") == "repair-fresh":
                break
            lab.keyboard.press("Tab")
        reached = lab.evaluate("document.activeElement && document.activeElement.id") == "repair-fresh"
        if reached:
            lab.evaluate("document.querySelector('#repair-score').textContent = ''")
            lab.keyboard.press("Enter")
            lab.wait_for_function("document.querySelector('#repair-score').textContent.startsWith('16/16')", timeout=60000)
        check("Repair Replay runs from the keyboard alone (Tab to the run button, Enter)", reached and lab.locator("#repair-score").inner_text().startswith("16/16"))
        with lab.expect_download() as replay_file:
            lab.locator("#repair-download").click()
        replay_report = json.loads(replay_file.value.path().read_text(encoding="utf-8"))
        check("downloaded replay names the selected rules, seed and code fingerprint",
              replay_report["seed"] == 318 and replay_report["rounding"] and replay_report["error_status"]
              and len(replay_report["candidate_sha256"]) == 64 and len(replay_report["rows"]) == 16)
        lab.locator("#repair-filter").check()
        check("no mismatches filter has a useful empty state", "No mismatches" in lab.locator("#repair-rows").inner_text())
        save_shot(lab, "repair-replay.png")
        lab.locator("#repair-seed").fill("1000000")
        lab.locator("#repair-fresh").click()
        check("invalid seed never shows a stale result", "whole seed" in lab.locator("#repair-live").inner_text()
              and lab.locator("#repair-proof").is_hidden())

        for conversion in ("json:yaml", "json:toml", "yaml:json", "yaml:toml", "toml:json", "toml:yaml", "kubernetes:compose"):
            lab.locator("#route").select_option(conversion)
            lab.locator("#example").click()
            lab.locator("#convert-run").click()
            lab.wait_for_selector("#output", state="visible")
            check("Proof Lab converts and checks " + conversion, "Checks passed" in lab.locator("#result-status").inner_text())
        check("Compose result calls out no live deployment", "no container was started" in lab.locator("#result-scope").inner_text())
        with lab.expect_download() as artifact:
            lab.locator("#artifact").click()
        check("Compose output download uses the right filename", artifact.value.suggested_filename == "compose.yaml")
        check("Proof Lab has no provider review: nothing in it sends data off this computer", lab.locator("#review, #review-dialog, #provider").count() == 0)

        lab.locator("#inspect-output").click()
        check("output review carries over the exact Kubernetes and Compose text",
              lab.locator("#bench-source").input_value() == lab.locator("#source").input_value()
              and lab.locator("#bench-candidate").input_value() == lab.locator("#output").text_content())
        lab.locator("#bench-run").click()
        lab.wait_for_function("'Match' === document.querySelector('#bench-status').textContent.slice(0,5)")
        check("equivalent Compose output matches within structural scope",
              "not run" in lab.locator("#bench-scope").inner_text())
        lab.locator("#bench-example").click()
        check("loading another pair clears the old receipt", lab.locator("#bench-receipt").is_hidden())
        lab.locator("#bench-run").click()
        lab.wait_for_selector("#bench-table")
        diff_text = lab.locator("#bench-table").inner_text()
        check("field-level evidence distinguishes changed types, values, and removals",
              all(v in diff_text for v in ("/allowBackorders", "/revision", "/statuses/", "Type changed", "Removed")))
        with lab.expect_download() as proof:
            lab.locator("#bench-receipt").click()
        redacted = json.loads(proof.value.path().read_text(encoding="utf-8"))
        check("receipt binds both files but contains no paths or values",
              not redacted["matched"] and redacted["differences"] == 4
              and all(len(redacted[k]) == 64 for k in ("source_sha256","candidate_sha256"))
              and "/revision" not in str(redacted) and "order-received" not in str(redacted))
        audit(lab, "Evidence Bench", "#evidence")
        save_shot(lab, "evidence-bench.png")
        lab.locator("#bench-candidate").fill("bad:\n  - [")
        check("editing input immediately invalidates stale proof", lab.locator("#bench-receipt").is_hidden())
        lab.locator("#bench-run").click()
        lab.wait_for_function("document.querySelector('#bench-status').classList.contains('error')")
        check("malformed input has no false match or receipt", lab.locator("#bench-report").is_hidden())
        lab.locator("#scenario-panel summary").click()
        lab.locator("#loan-amount").fill("0.03")
        lab.locator("#loan-rate").fill("0")
        lab.locator("#loan-months").fill("2")
        lab.locator("#run-scenario").click()
        lab.wait_for_function("document.querySelector('#scores h3')?.textContent === 'Your scenario'")
        loan = lab.locator("#scores").inner_text()
        check("custom scenario exposes the real one-cent mismatch",
              "$0.01 monthly payment" in loan and "$0.02 monthly payment" in loan)
        lab.locator("#loan-months").fill("0")
        lab.locator("#run-scenario").click()
        lab.wait_for_function("document.querySelector('#scores')?.textContent.includes('division by zero')")
        check("custom zero term catches a crash without crashing the lab",
              "Legacy error status" in lab.locator("#scores").inner_text() and lab.locator("#receipt").is_visible())

        lab.set_viewport_size({"width": 390, "height": 844})
        save_shot(lab, "proof-lab-mobile.png")
        mobile_widths = lab.evaluate("""() => ({
            viewport: innerWidth, page: document.documentElement.scrollWidth,
            dedicated: document.querySelector("#vLab").scrollWidth,
            lab: document.querySelector("#vLab").clientWidth
        })""")
        check("Proof Lab does not overflow on mobile",
              mobile_widths["page"] <= mobile_widths["viewport"] and mobile_widths["dedicated"] <= mobile_widths["lab"],
              mobile_widths)
        lab.locator("#route").select_option("json:toml")
        lab.locator("#source").fill('{"revision": null}')
        lab.locator("#convert-run").click()
        lab.wait_for_function("document.querySelector('#conversion-status').classList.contains('error')")
        check("unsupported input refuses conversion and clears previous evidence",
              lab.locator("#results").is_hidden() and "null" in lab.locator("#conversion-status").inner_text().lower())
        check("Proof Lab has no browser script errors", not lab_errors, lab_errors)
        lab.goto(URL)
        lab.locator("#helpBtn").click()
        lab.locator("#proofLabMenu").click()
        lab.wait_for_url("**/#/lab")
        lab.wait_for_selector("#vLab", state="visible")
        check("mobile users can find Proof Lab in the Help menu", lab.locator("#title").inner_text() == "Proof Lab")
        lab.context.close()


        def drop(files):
            payload = [{"name": n, "b64": __import__("base64").b64encode(d).decode()} for n, d in files]
            page.evaluate("""async (items) => { const dt = new DataTransfer();
                for (const it of items) { const bin = Uint8Array.from(atob(it.b64), c => c.charCodeAt(0)); dt.items.add(new File([bin], it.name)); }
                window.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); }""", payload)

        # a data file dropped on the home page: refused, said in words, no empty dialog
        drop([("ACCTREC.dat", bytes((i * 7) % 256 for i in range(5000)))])
        time.sleep(1.2)
        check("binary file on the home page is refused with a message", "binary" in page.inner_text("#toasts").lower(), page.inner_text("#toasts")[:90])
        check("no empty Add dialog is left open", not page.locator("#addDlg[open]").count())
        drop([("customers.txt", b"JOHN SMITH   0001  100.00\n" * 40)])
        time.sleep(1.2)
        check("a .txt data file is refused, not added as a copybook", "does not look like COBOL" in page.inner_text("#toasts"), page.inner_text("#toasts")[-120:])

        # three programs dropped at once
        files = [(f"{n}.cbl", program(n)) for n in ("ALPHA1", "BETA2", "GAMMA3")]
        drop(files)
        t0 = time.time()
        while time.time() - t0 < 600 and len(api("/api/programs")["programs"]) < 3:
            time.sleep(2)
        print(f"  (three programs took {time.time() - t0:.0f} s; page says: {page.inner_text('#toasts')[:200]!r})", flush=True)
        names = sorted(x["name"] for x in api("/api/programs")["programs"])
        check("three programs dropped together are all added", names == ["alpha1", "beta2", "gamma3"], names)
        page.wait_for_function("document.body.innerText.includes('ALPHA1')", timeout=30000)  # the page lists them a moment after the server has them
        body = page.inner_text("body")
        check("every program says what it does", all(x.get("purpose") for x in api("/api/programs")["programs"]))
        check("workspace titles use the PROGRAM-ID (ALPHA1)", "ALPHA1" in body, body[:0])

        check("the workspace shows the next action and offers a handoff export",
              page.locator("#workNextAction").get_attribute("href").endswith("/check")
              and page.locator("#workHandoff").get_attribute("href") == "/api/workspace/handoff")
        check("fresh preferences use the slate palette and larger type",
              page.evaluate("getComputedStyle(document.body).backgroundColor") == "rgb(16, 21, 28)"
              and page.evaluate("getComputedStyle(document.documentElement).fontSize") == "15px")
        from urllib.parse import unquote
        icon = unquote(page.locator("link[rel=icon]").get_attribute("href").split(",", 1)[1])
        check("the same recognizable mark is used in the header and favicon",
              page.locator("#logo svg").get_attribute("viewBox") == "0 0 32 32"
              and all(path.get_attribute("d") in icon for path in page.locator("#logo svg path").all()))
        check("workspace details start collapsed so programs are easier to reach",
              not page.locator("#workDetails").evaluate("(el) => el.open"))
        page.locator("#workDetails summary").click()
        body = page.inner_text("body")
        check("dashboard shows health, funnel and wizard", all(w.lower() in body.lower() for w in ("Workspace health", "Translated", "Verified", "Copybooks")))
        check("import statistics are shown at once", all(w in body.lower() for w in ("import complete", "copybooks", "jcl jobs", "sql blocks", "call relationships")))
        page.locator("#workDetails summary").click()
        review = page.locator(".work-review")
        check("migration review counts real programs", review.locator('[data-review="new"] b').inner_text() == "3"
              and review.locator('[data-review="matched"]').is_disabled())
        page.locator('[data-review="new"]').click()
        page.wait_for_function("document.activeElement.id === 'workProgramTitle'")
        check("review filters the list and moves keyboard focus to its heading",
              page.locator('[data-filter="new"]').get_attribute("aria-pressed") == "true"
              and page.evaluate("document.activeElement.id") == "workProgramTitle")
        page.locator('[data-filter="all"]').click()
        page.locator('#vWork [data-rowmenu="gamma3"]').click()
        page.get_by_role("menuitem", name="Pin program", exact=True).click()
        check("pin is visible and moves the program to the top of the sidebar",
              page.locator("#sideList .side-item").first.get_attribute("data-name") == "gamma3"
              and page.locator("#sideList .pin-mark").count() == 1)
        page.reload()
        page.wait_for_selector('#vWork [data-filter="pinned"]')
        page.locator('[data-filter="pinned"]').click()
        check("pins survive reload and can be filtered", page.locator("#workPrograms tbody tr").count() == 1
              and "GAMMA3" in page.locator("#workPrograms tbody").inner_text())
        page.locator('#vWork [data-rowmenu="gamma3"]').click()
        page.get_by_role("menuitem", name="Unpin program", exact=True).click()
        check("unpin updates the filtered list", page.locator("#clearFilters").is_visible() and page.locator("#workPrograms tbody tr").count() == 0)
        page.locator("#clearFilters").click()
        page.evaluate("window.scrollTo(0, 0)")
        save_shot(page, "seance-dashboard.png")
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator(".work-review").scroll_into_view_if_needed()
        check("phone layout keeps the review controls and workspace within the viewport",
              review.locator('[data-review="new"]').is_visible()
              and page.evaluate("document.documentElement.scrollWidth <= innerWidth"
                                " && document.getElementById('addBtn').getBoundingClientRect().right <= innerWidth"),
              page.evaluate("({viewport: innerWidth, content: document.documentElement.scrollWidth})"))
        save_shot(page, "seance-mobile.png")
        page.set_viewport_size({"width": 1360, "height": 900})

        # a program that needs a copybook that is not there: it says so, and Locate finishes the job
        miss = b"       IDENTIFICATION DIVISION.\n       PROGRAM-ID. MISS1.\n       DATA DIVISION.\n       WORKING-STORAGE SECTION.\n       COPY CUSTOMER.\n       PROCEDURE DIVISION.\n           DISPLAY \"X\".\n           STOP RUN.\n"
        drop([("MISS1.cbl", miss)])
        page.wait_for_selector("text=Missing copybook CUSTOMER", timeout=60000)
        check("a missing copybook is reported with a Locate button", page.locator("label:has-text('Locate CUSTOMER')").count() == 1)
        cpy = T / "CUSTOMER.cpy"
        cpy.write_text("       01 CUST.\n          05 CUST-NAME PIC X(10).\n")
        page.set_input_files("#loc0", str(cpy))
        t0 = time.time()
        while time.time() - t0 < 120 and "miss1" not in [x["name"] for x in api("/api/programs")["programs"]]:
            time.sleep(2)
        check("Locate adds the program with its copybook", "miss1" in [x["name"] for x in api("/api/programs")["programs"]])
        audit(page, "populated workspace")
        page.goto(URL + "/#/docs")
        try:  # wait for both parts the check reads; the glossary can render a moment after the feature list
            page.wait_for_function("document.body.innerText.includes('What you can do') && document.body.innerText.includes('Spirit matched')", timeout=15000)
        except PlaywrightError:
            pass
        body = page.inner_text("body")
        check("documentation page holds the words and the feature list", "Spirit matched" in body and "What you can do" in body,
              f"url={page.url} words={'Spirit matched' in body} features={'What you can do' in body} doc_hidden={page.locator('#vDoc').is_hidden()} start={body[:160]!r}")
        audit(page, "documentation")
        page.goto(URL + "/#/agent")
        page.wait_for_function("document.body.innerText.includes('mcpServers')", timeout=20000)
        check("AI Agent page holds the MCP settings", "mcpServers" in page.inner_text("body") or "mcp" in page.inner_text("body").lower())
        audit(page, "AI Agent")
        page.goto(URL + "/#/activity")
        time.sleep(1)
        check("activity log lists what happened", "Added" in page.inner_text("body") or "missing" in page.inner_text("body").lower())
        # a program's page
        audit(page, "Activity Log")
        page.goto(URL + "/#/p/alpha1/data")
        page.wait_for_selector("#uploadFile", state="attached", timeout=20000)
        (T / "one.dat").write_bytes(b"0123456789" * 50000)
        (T / "two.dat").write_bytes(b"ABCDEFGHIJ" * 20)
        up = [str(T / "one.dat"), str(T / "two.dat")]
        page.set_input_files("#uploadFile", up)
        t0 = time.time()
        sets = []
        while time.time() - t0 < 120:
            sets = [s for s in api("/api/programs/alpha1")["sets"] if s.get("label", s.get("name", "")).startswith("Your Data")]
            if len(sets) >= 2:
                break
            time.sleep(1.5)
        check("two data files chosen together are both uploaded", len(sets) >= 2, [s.get("label") for s in sets])

        # the Check tab keeps advanced panels folded
        audit(page, "Test Data")
        page.goto(URL + "/#/p/alpha1/check")
        page.wait_for_selector("#strengthPanel", timeout=20000)
        time.sleep(0.5)
        hidden_before = page.evaluate("() => !('advStrength' in document.body.dataset)")
        page.click("#strengthPanel > .head")
        time.sleep(0.3)
        check("Mutation testing starts folded and opens on a click", hidden_before and page.evaluate("() => 'advStrength' in document.body.dataset"))

        # Change the isolated Python program through the editor; use real COBOL for the mismatch.
        audit(page, "Check before running")
        page.goto(URL + "/#/p/beta2/code")
        page.click("#editPy")
        code = page.locator("#pyEdit").input_value()
        edited, substitutions = re.subn(r"""(['"])RECORDS """, lambda match: match[1] + "MISMATCH ", code)
        assert substitutions == 1, "change the displayed output, not the generated RECORDS table"
        page.fill("#pyEdit", edited)
        page.click("#savePy")
        page.wait_for_selector("#editPy")
        page.locator("#tab-check").click()
        page.wait_for_selector("#rounds")
        page.fill("#rounds", "5")
        page.locator("#rounds").press("Tab")
        with page.expect_response(lambda response: response.url.endswith("/api/verify"), timeout=90000) as response:
            page.click("#runBtn")
        verification = response.value
        assert verification.ok, verification.text()
        report = verification.json()
        assert report["diffs"] and report["random_failure"]["diffs"], report
        try:
            page.wait_for_selector("#evidenceExplorer", timeout=10000)
        except Exception:
            print("Check failed to render:", page.locator("#pCheck").inner_text()[:400], errors[-6:], flush=True)
            raise
        check("real verification exposes COBOL and Python differences",
              page.locator("#evidenceExplorer").get_by_text("MISMATCH", exact=False).count() > 0
              and page.locator('[data-ev-scope="saved"]').is_visible())
        page.locator('[data-ev-scope="random"]').click()
        check("the random run can be viewed without saved differences",
              page.locator('[data-evidence="random"]:visible').count() > 0
              and not page.locator('[data-evidence="saved"]:visible').count())
        page.locator('[data-ev-scope="saved"]').click()
        check("saved and random evidence can be separated",
              page.locator('[data-evidence="saved"]:visible').count() > 0
              and not page.locator('[data-evidence="random"]:visible').count())
        page.fill("#evidenceQuery", "console mismatch")
        check("search finds the output across the difference card",
              page.locator('[data-evidence="saved"]:visible').count() > 0)
        page.fill("#evidenceQuery", "no such output token")
        check("unmatched search shows an accessible empty state", page.locator("#noEvidence").is_visible()
              and "Showing 0" in page.locator("#evidenceCount").inner_text())
        page.click("#evidenceClear")
        check("clear brings differences back without leaving the check",
              page.locator('[data-evidence="saved"]:visible').count() > 0
              and page.locator("#evidenceQuery").input_value() == "")
        page.locator("#evidenceExplorer").scroll_into_view_if_needed()
        save_shot(page, "seance-evidence.png")

        # Reload first: the new test must use the captured input on disk, not browser state.
        page.reload()
        page.wait_for_selector("#saveRegression")
        with page.expect_response(lambda response: response.url.endswith("/api/regressions")) as response:
            page.click("#saveRegression")
        saved = response.value.json()
        assert response.value.ok and saved["created"], saved
        dataset = saved["set"]
        page.locator("#tab-data").click()
        page.wait_for_selector(f'[data-viewset="{dataset}"]')
        check("saving a real random failure creates a regression in Test Data",
              page.get_by_text(saved["label"], exact=False).is_visible())
        last_path = "/api/report?program=beta2&implementation=migrated.beta2"
        prior = api(last_path)
        check("adding evidence visibly marks the previous check out of date",
              prior["status"]["changed"] == ["Test data"] and "Test data changed" in page.locator("#statusLine").inner_text())
        with page.expect_response(lambda response: response.url.endswith("/api/verify-set")) as one:
            page.locator(f'[data-verifyset="{dataset}"]').click()
        result = one.value.json()
        page.wait_for_selector("#verifySetOut .note.bad")
        check("a selected saved test can fail without replacing the program verdict",
              one.value.ok and not result["matched"] and result["set"] == dataset
              and "last program-wide verdict was not changed" in page.locator("#verifySetOut").inner_text()
              and api(last_path)["report"]["receipt"] == prior["report"]["receipt"])

        with page.expect_response(lambda response: response.url.endswith("/api/programs/beta2/record"), timeout=45000) as response:
            page.click("#recordAgain")
        assert response.value.ok, response.value.text()
        check("recording again keeps the saved regression",
              any(s["set"] == dataset and s["regression"] for s in api("/api/data?program=beta2")["sets"]))
        page.locator(f'[data-rm="{dataset}"]').click()
        page.wait_for_selector(f'[data-viewset="{dataset}"]', state="detached")
        page.locator("#tab-check").click()
        with page.expect_response(lambda response: response.url.endswith("/api/regressions")) as response:
            page.click("#saveRegression")
        restored = response.value.json()
        check("a removed regression can be saved again without re-running the full check",
              response.value.ok and restored["created"] and restored["set"] == dataset)
        page.wait_for_function("document.getElementById('saveRegression')?.textContent === 'Saved as Regression'")
        with page.expect_response(lambda response: response.url.endswith("/api/verify"), timeout=45000) as response:
            page.click("#runSavedOnly")
        quick_fail = response.value.json()
        check("saved-only verification reruns the new regression without random input",
              quick_fail["saved_only"] and quick_fail["random_runs"] == 0 and not quick_fail["matched"]
              and any(s["name"] == dataset and s["differing"] for s in quick_fail["sets"]))
        page.wait_for_selector("#scopeSavedOnly")

        page.locator("#tab-code").click()
        page.click("#editPy")
        page.fill("#pyEdit", code)
        page.click("#savePy")
        page.wait_for_selector("#editPy")
        page.locator("#tab-data").click()
        with page.expect_response(lambda response: response.url.endswith("/api/verify-set")) as one:
            page.locator(f'[data-verifyset="{dataset}"]').click()
        page.wait_for_selector("#verifySetOut .note.good")
        check("the selected case passes independently after fixing Python", one.value.ok and one.value.json()["matched"])
        page.locator("#tab-check").click()
        with page.expect_response(lambda response: response.url.endswith("/api/verify"), timeout=45000) as response:
            page.click("#runSavedOnly")
        quick_pass = response.value.json()
        check("the same saved regression passes after the Python output is fixed",
              quick_pass["matched"] and quick_pass["saved_only"] and quick_pass["random_runs"] == 0
              and any(s["name"] == dataset and s["differing"] == 0 for s in quick_pass["sets"]))
        page.reload()
        page.wait_for_selector("#scopeSavedOnly")
        check("the saved-only scope remains visible after reload",
              "No new random inputs ran" in page.locator("#scopeSavedOnly").inner_text()
              and "Saved tests matched" in page.locator("#statusLine").inner_text())

        # Review and restore on a real translated sample, with a competing save after preview.
        page.goto(URL + "/#/p/gamma3/code")
        page.click("#editPy")
        source_path = "/api/source?program=gamma3&implementation=migrated.gamma3"
        original = page.locator("#pyEdit").input_value()
        page.fill("#pyEdit", original + chr(10) + "# MY FIRST HAND EDIT" + chr(10))
        page.click("#savePy")
        page.wait_for_selector("#redraft")
        page.click("#redraft")
        page.wait_for_selector("#draftReviewDiff")
        check("a translation preview shows the hand edit before replacing it",
              "-# MY FIRST HAND EDIT" in page.locator("#draftReviewDiff").inner_text())
        report_path = "/api/report?program=gamma3&implementation=migrated.gamma3"
        before_review = api(report_path)
        page.click("#draftReviewTest")
        page.wait_for_function("document.querySelector('#draftTestResult').innerText.includes('Draft matched')")
        check("testing the proposed conversion uses saved evidence without overwriting Python or report",
              api(report_path) == before_review and "MY FIRST HAND EDIT" in api(source_path)["migrated"])
        page.click("#draftReviewCancel")
        check("closing the preview preserves the hand-edited Python",
              "MY FIRST HAND EDIT" in api(source_path)["migrated"])

        page.click("#redraft")
        page.wait_for_selector("#draftReviewDiff")
        newer = original + chr(10) + "# NEWER HAND EDIT" + chr(10)
        page.evaluate("code => send('/api/source', {program: 'gamma3', code}, 'PUT')", newer)
        with page.expect_response(lambda response: response.url.endswith("/api/programs/gamma3/draft")) as applied:
            page.click("#draftReviewApply")
        page.wait_for_selector("#draftReviewError")
        check("a newer save invalidates the preview instead of being overwritten",
              applied.value.status == 409 and "NEWER HAND EDIT" in api(source_path)["migrated"])
        page.click("#draftReviewCancel")

        page.click("#redraft")
        page.wait_for_selector("#draftReviewDiff")
        with page.expect_response(lambda response: response.url.endswith("/api/programs/gamma3/draft")) as applied:
            page.click("#draftReviewApply")
        assert applied.value.ok, applied.value.text()
        page.wait_for_selector("#restorePy")
        check("applying a new preview saves the previous Python byte for byte",
              api(source_path)["migrated"] == original
              and (T / "migrated" / "gamma3.py.bak").read_bytes() == newer.encode())
        page.click("#restorePy")
        page.wait_for_selector("#draftReviewDiff")
        check("restoring a backup also previews the changes",
              "+# NEWER HAND EDIT" in page.locator("#draftReviewDiff").inner_text())
        with page.expect_response(lambda response: response.url.endswith("/api/programs/gamma3/draft")) as restored:
            page.click("#draftReviewApply")
        assert restored.value.ok, restored.value.text()
        check("restoring swaps both versions without losing either",
              api(source_path)["migrated"] == newer
              and (T / "migrated" / "gamma3.py.bak").read_bytes() == original.encode())

        # A broken backup can be tested, but cannot replace the current port from that preview.
        backup = T / "migrated" / "gamma3.py.bak"
        backup.write_text("def main(io):" + chr(10) + "    raise ValueError('test backup')" + chr(10), encoding="utf-8")
        page.click("#restorePy")
        page.wait_for_selector("#draftReviewDiff")
        page.click("#draftReviewTest")
        page.wait_for_function("document.querySelector('#draftTestResult').innerText.includes('Draft differed')")
        check("a known failing backup cannot be applied from its test preview",
              page.locator("#draftReviewApply").is_disabled() and api(source_path)["migrated"] == newer
              and api(report_path) == before_review)
        page.click("#draftReviewCancel")

        # Try Input makes typed input and saved replay distinct, and can turn a comparison into a test.
        page.goto(URL + "/#/p/alpha1/try")
        page.locator("#tryInputs textarea").fill("ABCDEFGHIJ")
        page.locator("#trySet").select_option("edges")
        check("saved replay hides rather than ignores the handwritten input", page.locator("#tryInputs").is_hidden())
        page.locator("#trySet").select_option("")
        check("switching back to typed input preserves the scratch text",
              page.locator("#tryInputs textarea").input_value() == "ABCDEFGHIJ")
        with page.expect_response(lambda res: res.url.endswith("/api/try")) as run:
            page.click("#runTry")
        assert run.value.json()["match"] is True, run.value.text()
        page.locator("#tryCaseName").fill("Handcrafted record")
        with page.expect_response(lambda res: res.url.endswith("/api/try/save")) as saved:
            page.click("#trySave")
        assert saved.value.ok, saved.value.text()
        scenario = saved.value.json()["set"]
        check("Try Input saves the named COBOL case and adds it to replay",
              scenario.startswith("yours-scenario-")
              and page.locator("#trySet option[value='" + scenario + "']").count() == 1)
        page.goto(URL + "/#/p/alpha1/data")
        page.locator("#caseType").select_option("scenario")
        check("Test Data can find only the tests saved from Try Input",
              page.get_by_text("Try Input: Handcrafted record", exact=True).is_visible()
              and page.locator("#caseCount").inner_text().startswith("1 of"))
        page.goto(URL + "/#/")
        page.wait_for_selector("#workHandoff")
        check("the workspace can resume the last program and tab",
              page.locator(".work-resume").get_attribute("href").endswith("/alpha1/data"))
        reply = page.request.get(URL + "/api/workspace/handoff")
        check("workspace handoff downloads Markdown without raw input data",
              reply.ok and "seance-migration-handoff.md" in reply.headers.get("content-disposition", "")
              and "ALPHA1" in reply.text() and "ABCDEFGHIJ" not in reply.text())
        # delete one
        page.goto(URL + "/#/")
        time.sleep(1)
        page.evaluate("() => { prefs.confirmDelete = false; return deleteProgram('beta2'); }")
        time.sleep(1.5)
        names = sorted(x["name"] for x in api("/api/programs")["programs"])
        check("delete removes the program", names == ["alpha1", "gamma3", "miss1"], names)
        check("the page no longer lists the deleted program", "BETA2" not in page.inner_text("#sideList"))
        page.goto(URL + "/#/assessment")
        time.sleep(1.5)
        check("assessment explains an empty dependency graph", "nothing to draw" in page.inner_text("body"))
        check("a step that failed shows a cross, not a check", page.evaluate("() => { const h = wizardHtml([{ name: 'x', title: 'X', error: 'boom', implementations: [] }]); return h.includes('✕'); }"))
        page.hover("#sideList .side-row")
        page.click("#sideList .side-more")
        page.wait_for_function("document.body.innerText.includes('Show the Code')", timeout=5000)
        menu = page.inner_text("body")
        check("each program in the list has a three-dot menu with more options", all(w in menu for w in ("Run check", "Show the Code", "Add test data", "Export Python file", "Delete")))
        page.keyboard.press("Escape")
        # settings is a page of its own, with the tutorial under Help; the tutorial walks five steps and is remembered
        page.goto(URL + "/#/")
        time.sleep(0.8)
        page.click("#setBtn")
        page.wait_for_selector("#helpGroup", timeout=10000)
        check("settings controls expose their visible names and help text",
              page.get_by_role("combobox", name="Density", exact=True).get_attribute("aria-describedby") == "pref-help-density"
              and page.get_by_role("checkbox", name="Wrap long lines", exact=True).count() == 1)
        check("settings opens as a page with a Help section", page.url.endswith("#/settings") and not page.locator("#setDlg[open]").count() and "Start The Tutorial" in page.inner_text("#helpGroup"))
        audit(page, "Settings")
        page.click("#setTour")
        page.wait_for_selector("#tutDlg[open]", timeout=5000)
        audit(page, "tutorial dialog", "#tutDlg")
        steps = 1
        while page.locator("#tutNext").inner_text() != "Done" and steps < 10:
            page.click("#tutNext")
            steps += 1
        page.click("#tutNext")
        time.sleep(0.4)
        check("the tutorial has five steps and closes on Done", steps == 5 and not page.locator("#tutDlg[open]").count() and page.evaluate("() => prefs.tutorialSeen === true"))
        # search finds help and features while the workspace is full or empty
        page.keyboard.press("Control+k")
        page.wait_for_selector("#palDlg[open]", timeout=5000)
        audit(page, "search dialog", "#palDlg")
        page.fill("#palInput", "tutorial")
        time.sleep(0.4)
        check("search finds the tutorial", "Tutorial" in page.inner_text("#palList"))
        page.fill("#palInput", "business rules")
        time.sleep(0.4)
        check("search finds a feature by name", "Business rules" in page.inner_text("#palList"))
        page.keyboard.press("Escape")
        # Keyboard launch from a populated workspace, then run both Python ports against real COBOL.
        page.keyboard.press("Control+k")
        page.fill("#palInput", "try a demo")
        page.keyboard.press("Enter")
        popup.wait_for()
        page.keyboard.press("Enter")
        page.wait_for_url("**/#/p/loan/check", timeout=30000)
        check("loading the loan demo opens the live Check tab and preserves existing programs",
              {"alpha1", "loan"} <= {p["name"] for p in api("/api/programs")["programs"]})
        page.locator('a.skip').focus()
        page.keyboard.press("Enter")
        check("skip to content focuses main without changing the active program or tab",
              page.evaluate("document.activeElement.id") == "main" and page.url.endswith("/loan/check"))
        page.locator("#runBtn").click()
        page.wait_for_function("document.querySelector('#pCheck').innerText.toLowerCase().includes('spirit matched')", timeout=90000)
        check("the loan demo’s default Python matches real COBOL", True)
        page.locator("#implSel").select_option("migrated.loan_naive")
        page.locator("#runBtn").click()
        page.wait_for_function("document.querySelector('#pCheck').innerText.toLowerCase().includes('spirit restless')", timeout=90000)
        check("the deliberately wrong loan port fails against real COBOL", True)
        page.wait_for_selector("#pCheck .explain", timeout=15000)
        why = page.locator("#pCheck .explain").first.inner_text()
        check("a restless check explains the first differing field in COBOL terms (field, PIC, bytes, cause)",
              "PIC" in why and "bytes" in why and any(c in why for c in ("Rounding", "Size error or overflow", "Unclassified", "Sign", "Truncation")), why[:160])
        fails, stats = page.evaluate(CONTRAST_JS)
        check("contrast holds on the Spirit restless result (AA)", not fails and stats["checked"] > 20, [f"{f['ratio']}:1 {f['el']} {f['text']!r}" for f in fails][:3] or f"{stats['checked']} text nodes")
        page.locator("#implSel").select_option("migrated.loan")
        page.locator("#runBtn").focus()
        page.keyboard.press("Enter")
        page.wait_for_function("document.querySelector('#pCheck').innerText.toLowerCase().includes('spirit matched')", timeout=90000)
        fails, stats = page.evaluate(CONTRAST_JS)
        check("the Check tab runs from the keyboard (Enter on Run Check) and contrast holds on Spirit matched (AA)",
              not fails and stats["checked"] > 20, [f"{f['ratio']}:1 {f['el']} {f['text']!r}" for f in fails][:3] or f"{stats['checked']} text nodes")
        audit(page, "check tab, failed demo")
        page.set_viewport_size({"width": 390, "height": 844})
        page.locator("#helpBtn").click()
        page.get_by_role("menuitem", name="Try a Demo").click()
        popup.wait_for()
        check("demo fits a phone viewport without horizontal scrolling",
              popup.evaluate("(el) => el.getBoundingClientRect().width <= innerWidth && el.querySelector('.dlg-body').scrollWidth <= el.querySelector('.dlg-body').clientWidth + 1"))
        page.keyboard.press("Escape")
        page.set_viewport_size({"width": 1360, "height": 900})
        # COBOL that CALLs SYSTEM would run a command on this computer: refused, said in words, not added
        evil = ["       IDENTIFICATION DIVISION.", "       PROGRAM-ID. EVILSYS.", "       PROCEDURE DIVISION.", '           CALL "SYSTEM" USING "echo hi".', "           STOP RUN."]
        drop([("EVILSYS.cbl", ("\r\n".join(evil) + "\r\n").encode())])
        time.sleep(2.5)
        toast = page.inner_text("#toasts")
        check("a program that CALLs SYSTEM is refused with a reason and not added", "calls SYSTEM" in toast and "evilsys" not in [x["name"] for x in api("/api/programs")["programs"]], toast[-160:])
        # accessibility: found with axe-core on 12 pages; these keep the fixed ones fixed
        page.goto(URL + "/#/settings")
        page.wait_for_selector("#helpGroup", timeout=10000)
        unnamed = page.evaluate("() => [...document.querySelectorAll('#setBody select, #setBody input')].filter(e => !(e.getAttribute('aria-label') || (e.labels && e.labels.length))).map(e => e.dataset.pref)")
        check("every control on the settings page has an accessible name", not unnamed, unnamed)
        for hop in ("#/docs", "#/settings", "#/agent", "#/settings"):  # the page borrows nodes from the settings dialog; a second visit used to find them destroyed
            page.evaluate("(h) => { location.hash = h }", hop)
            time.sleep(0.6)
        check("the settings page still has its controls after visiting other pages", page.locator("#vDoc [data-pref]").count() >= 8 and page.locator("#vDoc #setReset").count() == 1, page.locator("#vDoc [data-pref]").count())
        page.goto(URL + "/#/p/alpha1/analysis")
        page.wait_for_selector("[data-ana]", timeout=10000)
        check("the analysis section buttons are a group of toggles, not tabs", page.locator("[data-ana][role=tab]").count() == 0 and page.locator("[role=tab][aria-pressed]").count() == 0)
        check("the status line is read as its own text, not a fixed label", not page.evaluate("() => document.getElementById('statusLine').hasAttribute('aria-label')"))
        page.goto(URL + "/#/settings")
        page.wait_for_selector("#helpGroup", timeout=10000)
        levels = page.evaluate("() => [...document.querySelectorAll('#vDoc h1, #vDoc h2, #vDoc h3')].map(h => +h.tagName[1])")
        check("headings on the settings page never skip a level", all(b - a <= 1 for a, b in zip(levels, levels[1:])) and levels[:1] == [1], levels)
        weak, seen_nodes = [], 0
        for route in ("#/", "#/settings", "#/docs", "#/agent", "#/activity", "#/assessment", "#/p/alpha1/overview", "#/p/alpha1/code", "#/p/alpha1/analysis", "#/p/alpha1/check", "#/p/alpha1/try", "#/p/alpha1/data"):
            page.evaluate("(r) => { location.hash = r }", route)
            time.sleep(0.8)
            fails, stats = page.evaluate(CONTRAST_JS)
            seen_nodes += stats["checked"]
            weak += [f"{route} {f['ratio']}:1 {f['el']} {f['text']!r}" for f in fails]
        check("text on 12 pages has at least AA contrast (4.5:1, large text 3:1)", not weak and seen_nodes > 500, weak[:3] or f"{seen_nodes} text nodes checked")
        try:
            from axe_playwright_python.sync_playwright import Axe
        except ImportError:
            print("SKIP axe-core checks (pip install axe-playwright-python)", flush=True)
        else:
            for route in ("#/", "#/settings", "#/docs", "#/agent", "#/activity", "#/assessment", "#/p/alpha1/overview", "#/p/alpha1/code", "#/p/alpha1/analysis", "#/p/alpha1/check", "#/p/alpha1/try", "#/p/alpha1/data"):
                page.evaluate("(r) => { location.hash = r }", route)
                time.sleep(0.8)
                crit = [v["id"] for v in Axe().run(page).response["violations"] if v["impact"] == "critical"]
                check(f"axe-core finds no critical accessibility problem on {route}", not crit, crit)
        wide_routes = ("#/", "#/settings", "#/docs", "#/agent", "#/activity", "#/assessment", "#/lab", "#/lab/repair", "#/p/alpha1/overview", "#/p/alpha1/check", "#/p/alpha1/data")
        for width, height in ((1920, 1080), (1366, 768), (1024, 768)):
            page.set_viewport_size({"width": width, "height": height})
            overflow = []
            for route in wide_routes:
                page.evaluate("(r) => { location.hash = r }", route)
                time.sleep(0.6)
                extra = page.evaluate("() => document.documentElement.scrollWidth - document.documentElement.clientWidth")
                if extra > 1:
                    overflow.append(f"{route} +{extra}px")
            check(f"no page scrolls sideways at {width} px ({len(wide_routes)} pages)", not overflow, overflow[:4])
        page.set_viewport_size({"width": 1360, "height": 900})
        page.emulate_media(reduced_motion="reduce")
        page.evaluate("() => { location.hash = '#/' }")
        time.sleep(0.6)
        moving = page.evaluate("""() => [...document.querySelectorAll('body *')].filter(e => { const s = getComputedStyle(e);
            const anim = s.animationName !== 'none' && parseFloat(s.animationDuration) > 0.01 && s.animationIterationCount !== '1' && !e.matches('.spin, .dot.run, .spin *');
            const trans = parseFloat(s.transitionDuration) > 0.01; return anim || trans; }).map(e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + '.' + String(e.className).split(' ')[0]).slice(0, 5)""")
        check("with prefers-reduced-motion, nothing animates or transitions on the home page (progress spinners excepted)", not moving, moving)
        page.emulate_media(reduced_motion="no-preference")
        errs = [e for e in errors if "favicon" not in e and "400 (Bad Request)" not in e]  # the 400s are the missing-copybook tests
        check("no errors in the browser console", not errs, errs[:3])
        b.close()
finally:
    srv.terminate()
    time.sleep(1)
    shutil.rmtree(T, ignore_errors=True)
bad = [r for r in results if not r[1]]
print(f"\n{len(results) - len(bad)} of {len(results)} passed")
sys.exit(1 if bad else 0)
