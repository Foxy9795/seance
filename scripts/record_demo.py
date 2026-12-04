"""Record the narrated 1080p demo video of Séance (2:30 to 2:50) on a throwaway copy of the project.
    python scripts/record_demo.py [--out FILE.mp4] [--voice NAME] [--no-voice] [--zoom 1.2]
It never touches your workspace. Needs Playwright with Microsoft Edge (and its video encoder once: python -m playwright install ffmpeg) and imageio-ffmpeg. The narration uses edge-tts (an
unofficial client for Microsoft Edge's read-aloud voices; it needs internet, and its terms for publishing are unclear). If
edge-tts fails, the Windows voice is used and a warning is printed. --no-voice writes a silent video plus narration.txt and
captions (.srt) with timings, so you can record your own voice. No logos, no music, no third-party names on screen.
Next to the video it writes: .srt captions, narration.txt, and a contact sheet with a frame every 5 seconds."""
from __future__ import annotations

import argparse
import asyncio
import base64
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import wave
from pathlib import Path

import imageio_ffmpeg
from playwright.sync_api import sync_playwright

SRC = Path(__file__).resolve().parent.parent
ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
ap.add_argument("--out", type=Path, default=Path.home() / "Desktop" / "seance-demo-final.mp4")
ap.add_argument("--voice", default="en-US-AvaMultilingualNeural")
ap.add_argument("--no-voice", action="store_true", help="silent video; read narration.txt yourself")
ap.add_argument("--zoom", type=float, default=1.2)
ap.add_argument("--port", type=int, default=8101)
A = ap.parse_args()
OUT = A.out
PORT = A.port
MIN_SECONDS, MAX_SECONDS, HARD_LIMIT = 150, 170, 175  # 2:30, 2:50, and fail above 2:55
TRIM = 1.5  # Playwright's first frames are a small, unsized window
ROOTS = [Path(os.environ["SEANCE_DEMO_DIR"])] if os.environ.get("SEANCE_DEMO_DIR") else []
T = Path(tempfile.mkdtemp(prefix="seance_demo_", dir=str(ROOTS[0]) if ROOTS else None))
AUDIO = T / "audio"
AUDIO.mkdir()
for d in ("seance", "web", "samples"):
    shutil.copytree(SRC / d, T / d, ignore=shutil.ignore_patterns("__pycache__"))
for d in ("legacy", "migrated", "fixtures"):
    (T / d).mkdir()
(T / "migrated" / "__init__.py").write_text("")
shutil.copy(SRC / "pyproject.toml", T / "pyproject.toml")
sys.path.insert(0, str(SRC))
from seance.recorder import cobol_env  # noqa: E402  the throwaway copy has no tools/, so hand it the repo's GnuCOBOL
env = dict(cobol_env(), PYTHONPATH=str(T))
PRIVATE = [s for s in {getpass.getuser(), str(Path.home()), str(Path.home()).replace("\\", "/")} if s and len(s) > 2]

# key: (caption on screen, narration). Numbers here are measured; scenes that show live results do not quote them.
S = {
    "cold": ("A Python port of a COBOL loan program. It looks right.",
             "This Python port of a COBOL loan program looks right. Séance runs the real COBOL beside it, on the same three loans."),
    "score1": ("Live COBOL: 1 of 3 cases match", "One of three. The port is wrong in two places, and nobody had to guess where."),
    "fix1": ("Repair 1: round the payment to cents", "Switch on the first repair: round the payment to cents, the way COBOL does. Two of three."),
    "fix2": ("Repair 2: return the legacy error status", "The second repair returns the old error status. Three of three."),
    "fresh": ("16 fresh cases from a seed", "Then sixteen fresh loans from a seed, so the result is not tuned to three examples."),
    "claim": ("", "Others translate COBOL. Séance proves it. Three hundred twenty-five of three hundred sixty-six NIST COBOL programs match, byte for byte."),
    "drop": ("Drop COBOL files to start", "Your own COBOL goes in by drag and drop. Séance compiles it, translates it, and the summary counts what it found."),
    "loan1": ("A hand-written port that uses floats", "Here is a hand-written loan port that uses floating point numbers."),
    "loan2": ("The real COBOL's saved answers vs the Python, every byte", "Séance replays every record the real COBOL answered through the Python and compares every byte. The judge is the compiled COBOL, never a guess."),
    "loan3": ("Spirit restless, explained", "Spirit restless. Séance names the COBOL field, its picture clause, the bytes on both sides, and the cause it can prove. Here the float port's interest has one digit too many for its field, so every later field moved."),
    "loan4": ("Séance's own translation", "Now Séance's own translation of the same program."),
    "loan5": ("Spirit matched", "Spirit matched. Every byte is the same."),
    "proof": ("Each verdict carries its hashes", "Each verdict is kept with the hashes of the COBOL, the Python and the test data, so it always belongs to exact files. But are the tests strong enough?"),
    "pay1": ("Payroll: mutation testing (it ran while we looked at the loan)", "While we looked at the loan, mutation testing planted twelve small bugs in the payroll Python, one at a time. The saved tests caught ten."),
    "pay2": ("Survivors are gaps: Generate Missing Tests", "Generate Missing Tests asked the real COBOL about the two survivors. It saved a new test that catches one, and showed the other never changes the output."),
    "kiro": ("", "Built with Kiro: specs first, steering rules for money, two hooks, a migration agent, and an MCP server that runs the original COBOL."),
    "outro": ("", "Séance is open source. Proof, not promises."),
}


def synth_edge(key: str, text: str) -> Path:
    import edge_tts
    mp3 = AUDIO / f"{key}.mp3"
    asyncio.run(edge_tts.Communicate(text, A.voice, rate="-2%", pitch="+0Hz").save(str(mp3)))
    return mp3


def synth_windows(key: str, text: str) -> Path:
    wav = AUDIO / f"{key}.win.wav"
    script = AUDIO / f"{key}.ps1"
    script.write_text("Add-Type -AssemblyName System.Speech; $s = New-Object System.Speech.Synthesis.SpeechSynthesizer; "
                      f"$s.SetOutputToWaveFile('{wav}'); $s.Speak([IO.File]::ReadAllText('{AUDIO / (key + '.txt')}')); $s.Dispose()", encoding="utf-8")
    (AUDIO / f"{key}.txt").write_text(text, encoding="utf-8")
    subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(script)], check=True, capture_output=True)
    return wav


VOICE_USED = "none (silent)" if A.no_voice else A.voice


def synth(key: str):
    global VOICE_USED
    text = S[key][1]
    wav = AUDIO / f"{key}.wav"
    if A.no_voice:
        seconds = max(2.0, len(text.split()) / 2.6)  # about 156 words a minute
        with wave.open(str(wav), "w") as w:
            w.setnchannels(1); w.setsampwidth(2); w.setframerate(44100); w.writeframes(b"\0\0" * int(44100 * seconds))
        return wav, seconds
    try:
        src = synth_edge(key, text) if VOICE_USED != "Windows" else synth_windows(key, text)
    except Exception as exc:  # no internet, or edge-tts changed
        if VOICE_USED != "Windows":
            print(f"WARNING: edge-tts failed ({type(exc).__name__}: {exc}). Using the Windows voice instead.", flush=True)
            VOICE_USED = "Windows"
        src = synth_windows(key, text)
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-loglevel", "error", "-i", str(src), "-ar", "44100", "-ac", "1", str(wav)], check=True)
    with wave.open(str(wav)) as w:
        return wav, w.getnframes() / w.getframerate()


NARR = {k: synth(k) for k in S}
print(f"voice: {VOICE_USED}; narration seconds: {sum(d for _, d in NARR.values()):.1f}", flush=True)

OVERLAY = """
((zoom) => {
  if (window.__cap) return;
  document.documentElement.style.zoom = String(zoom);
  const css = document.createElement('style');
  css.textContent = `#__cap{position:fixed;left:50%;bottom:24px;transform:translateX(-50%);z-index:99999;max-width:80%;padding:11px 22px;
    background:#120d08f0;color:#f6e7c8;border:1px solid #c9954a;border-radius:12px;font:600 21px/1.35 system-ui,sans-serif;text-align:center;
    transition:opacity .3s;pointer-events:none;box-shadow:0 8px 30px #000a}
    #__cur{position:fixed;width:20px;height:20px;border-radius:50%;background:#f0b35aaa;border:2px solid #fff;z-index:99999;pointer-events:none;
    transform:translate(-50%,-50%)}`;
  document.head.appendChild(css);
  const c = document.createElement('div'); c.id = '__cap'; c.style.opacity = 0; document.body.appendChild(c);
  const k = document.createElement('div'); k.id = '__cur'; document.body.appendChild(k);
  document.addEventListener('mousemove', (e) => { k.style.left = e.clientX + 'px'; k.style.top = e.clientY + 'px'; }, true);
  window.__cap = (t) => { c.textContent = t; c.style.opacity = t ? 1 : 0; };
})
"""


def overlay(page):
    page.evaluate(OVERLAY + f"({A.zoom})")


def api(path):
    return json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}" + path, timeout=30))


class Clock:
    """When each narration starts, relative to the start of the recording, so the audio and captions can be placed later."""

    def __init__(self):
        self.t0 = time.monotonic()
        self.marks: list[tuple[float, str]] = []
        self.busy_until = 0.0

    def now(self):
        return time.monotonic() - self.t0

    def speak(self, page, key, caption=True):
        self.until_done()
        _, dur = NARR[key]
        self.marks.append((self.now(), key))
        print(f"{self.now():6.1f}s  {key}", flush=True)
        self.busy_until = self.now() + dur + 0.5
        if page is not None:
            page.evaluate("t => window.__cap && window.__cap(t)", S[key][0] if caption else "")
            if caption and S[key][0]:
                shown = page.evaluate("() => { const c = document.getElementById('__cap'); return c ? [c.isConnected, c.textContent.slice(0, 30), getComputedStyle(c).opacity] : null }")
                print(f"         caption on page: {shown}", flush=True)

    def until_done(self, extra=0.0):
        left = self.busy_until + extra - self.now()
        if left > 0:
            time.sleep(left)


def guard(page, where):
    """Stop if the page shows the user name or the home folder (the throwaway copy lives in a temp folder under it)."""
    text = page.evaluate("() => document.body.innerText")
    leaked = [s for s in PRIVATE if s.lower() in text.lower()]
    if leaked:
        raise SystemExit(f"STOP: the page shows private text at '{where}'. Nothing was saved.")


def card(page, title, lines, small=None):
    page.evaluate("""([t, lines, small]) => { let d = document.getElementById('__card'); if (!d) { d = document.createElement('div'); d.id = '__card';
        d.style.cssText = 'position:fixed;inset:0;z-index:100000;background:radial-gradient(circle at 50% 38%,#2a1c10,#0d0906 72%);color:#f6e7c8;display:flex;flex-direction:column;align-items:center;justify-content:center;font-family:system-ui,sans-serif;text-align:center;padding:40px';
        document.body.appendChild(d); }
        const esc = (s) => s.replace(/[&<>]/g, (c) => ({'&': '&amp;', '<': '&lt;', '>': '&gt;'}[c]));
        d.innerHTML = '<h1 style="font-size:60px;margin:0 0 22px;color:#f0b35a;font-family:Georgia,serif">' + esc(t) + '</h1>'
          + '<ul style="list-style:none;padding:0;margin:0;font-size:27px;line-height:1.75">' + lines.map((l) => '<li>' + esc(l) + '</li>').join('') + '</ul>'
          + (small ? '<div style="margin-top:26px;text-align:left;font:16px/1.5 ui-monospace,Consolas,monospace;color:#e9d7b4;background:#1a120b;border:1px solid #6b4c2a;border-radius:10px;padding:16px 22px;max-width:1300px">' + small.map(esc).join('<br>') + '</div>' : '');
        d.style.display = 'flex'; }""", [title, lines, small])


def hide_card(page):
    page.evaluate("document.getElementById('__card') && (document.getElementById('__card').style.display='none')")


def move(page, selector):
    try:
        loc = page.locator(selector).first
        box = loc.bounding_box(timeout=3000) if page.locator(selector).count() else None
    except Exception:
        box = None
    if box:
        page.mouse.move(box["x"] + box["width"] / 2, box["y"] + box["height"] / 2, steps=20)


def click(page, selector):
    move(page, selector)
    time.sleep(0.4)
    page.locator(selector).first.click()


def wait_for(page, js, secs):
    try:
        page.wait_for_function(js, timeout=secs * 1000)
        return True
    except Exception:
        return False


def cobol(name: str) -> bytes:
    lines = ["       IDENTIFICATION DIVISION.", f"       PROGRAM-ID. {name}.", "       ENVIRONMENT DIVISION.", "       INPUT-OUTPUT SECTION.",
             "       FILE-CONTROL.", "           SELECT IN-FILE ASSIGN TO INFILE.", "       DATA DIVISION.", "       FILE SECTION.", "       FD IN-FILE.",
             "       01 REC PIC X(10).", "       WORKING-STORAGE SECTION.", "       01 N PIC 9(7) VALUE 0.", '       01 EOF PIC X VALUE "N".',
             "       PROCEDURE DIVISION.", "           OPEN INPUT IN-FILE.", '           PERFORM UNTIL EOF = "Y"',
             '               READ IN-FILE AT END MOVE "Y" TO EOF', "                   NOT AT END ADD 1 TO N", "               END-READ",
             "           END-PERFORM.", '           DISPLAY "RECORDS " N.', "           CLOSE IN-FILE.", "           STOP RUN."]
    return ("\n".join(lines) + "\n").encode()


def expect(page, js, secs, what):
    """Narration says what the screen shows. If the screen never shows it, stop: nothing is saved."""
    if not wait_for(page, js, secs):
        diag(page, what)
        raise SystemExit(f"STOP: '{what}' did not appear on screen; the narration would not match. Nothing was saved.")


def run_saved(page, impl, verdict):
    """Pick the Python, run the saved sets only, and wait for the verdict. A click can land while the page re-renders, so retry."""
    page.select_option("#implSel", impl)
    time.sleep(0.8)
    for _ in range(3):
        click(page, "#runSavedOnly")
        if wait_for(page, "/running both programs/i.test(document.querySelector('#pCheck').innerText)", 6):
            break
    expect(page, f"document.querySelector('#pCheck').innerText.toLowerCase().includes('spirit {verdict}') && !/running both programs/i.test(document.querySelector('#pCheck').innerText)", 90, f"Spirit {verdict} for {impl}")


def open_program(page, name):
    for _ in range(3):
        page.locator(".side-row", has_text=name).first.click()
        if wait_for(page, f"typeof S !== 'undefined' && S.name === '{name.lower()}'", 5):
            break
    page.evaluate("goTo(S.name, 'check')")
    page.wait_for_selector("#runBtn", state="visible", timeout=30000)
    overlay(page)
    page.evaluate("window.__cap && window.__cap('')")  # a new page starts without the last scene's caption
    print(f"opened {name}: S.name={page.evaluate('S.name')} url={page.url.split('#')[-1]}", flush=True)


def diag(page, label):
    """What the page shows when a wait did not finish (printed to the log, never to the video)."""
    try:
        info = page.evaluate("() => ({name: typeof S === 'object' ? S.name : null, toasts: (document.querySelector('#toasts') || {}).innerText,"
                             " score: (document.querySelector('#repair-score') || {}).textContent, live: (document.querySelector('#repair-live') || {}).textContent,"
                             " rounding: (document.querySelector('#repair-rounding') || {}).checked, status: (document.querySelector('#repair-status') || {}).checked,"
                             " check: ((document.querySelector('#pCheck') || {}).innerText || '').slice(0, 160), url: location.hash})")
    except Exception as exc:
        info = repr(exc)
    print(f"DIAG {label}: {info}", flush=True)


def kiro_lines() -> list[str]:
    """The real files, so the card shows what is in the repository."""
    k = SRC / ".kiro"
    specs = sorted(p.name for p in (k / "specs").iterdir() if p.is_dir())
    steering = sorted(p.name for p in (k / "steering").glob("*.md"))
    hooks = sorted(p.name for p in (k / "hooks").iterdir() if p.is_file())
    agents = sorted(p.name for p in (k / "agents").glob("*.md")) if (k / "agents").is_dir() else []
    auto = json.loads((k / "settings" / "mcp.json").read_text(encoding="utf-8"))["mcpServers"]["seance"].get("autoApprove", [])
    return [f".kiro/specs/        {', '.join(specs)}   (requirements, design, tasks)",
            f".kiro/steering/     {', '.join(steering)}",
            f".kiro/hooks/        {', '.join(hooks)}",
            f".kiro/agents/       {', '.join(agents)}",
            f".kiro/settings/mcp.json   seance MCP server: 14 tools, {len(auto)} read-only ones approved in advance"]


srv = subprocess.Popen([sys.executable, "-m", "seance", "serve", "--no-browser", "--port", str(PORT)], cwd=T, env=env,
                       stdout=subprocess.DEVNULL, stderr=open(T / "server.log", "w"))
vid_dir = T / "video"
total = 0.0
try:
    for _ in range(80):
        try:
            api("/api/about")
            break
        except Exception:
            time.sleep(0.5)
    # Before the recording starts: load the two demo programs, compile their COBOL, and run payroll's mutation test and gap
    # search on this same server. They take minutes while a video is being encoded, so the payroll scene shows these real
    # results instead of waiting for them on screen.
    html = urllib.request.urlopen(f"http://127.0.0.1:{PORT}/", timeout=30).read().decode("utf-8")
    token = re.search(r"const TOKEN = '([^']+)'", html).group(1)
    results = {}

    def post(path, body):
        req = urllib.request.Request(f"http://127.0.0.1:{PORT}{path}", data=json.dumps(body).encode(), method="POST",
                                     headers={"Content-Type": "application/json", "X-Seance-Token": token})
        return json.load(urllib.request.urlopen(req, timeout=900))

    t_prep = time.monotonic()
    for n in ("loan", "payroll"):
        subprocess.run([sys.executable, "-m", "seance", "samples", "load", n], cwd=T, env=env, capture_output=True)
    subprocess.run([sys.executable, "-c", "from seance.recorder import compile_legacy; [compile_legacy(n) for n in ('loan', 'payroll')]"],
                   cwd=T, env=env, capture_output=True)
    body = {"program": "payroll", "implementation": "migrated.payroll"}
    results["mutate"] = post("/api/mutate", body)
    results["gaps"] = post("/api/gapfill", body)
    print(f"prepared in {time.monotonic() - t_prep:.0f}s: mutation caught {results['mutate'].get('caught')} of {results['mutate'].get('total')}; "
          f"gap search saved {results['gaps'].get('saved')}", flush=True)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        b = p.chromium.launch(channel="msedge")
        ctx = b.new_context(viewport={"width": 1920, "height": 1080}, record_video_dir=str(vid_dir), record_video_size={"width": 1920, "height": 1080})
        page = ctx.new_page()
        page.add_init_script("try{localStorage.setItem('seance.prefs.v1', JSON.stringify({rounds: 5, guideSeen: true, tutorialSeen: true}))}catch(e){}")
        page.goto(f"http://127.0.0.1:{PORT}/#/lab/repair")
        page.wait_for_selector("#repair-run", state="visible", timeout=30000)
        overlay(page)
        clock = Clock()
        time.sleep(TRIM + 0.4)

        # 1. Cold open: Repair Replay
        clock.speak(page, "cold")
        move(page, "#repair-run")
        clock.until_done(-1.5)
        click(page, "#repair-run")
        expect(page, "document.querySelector('#repair-score').textContent.startsWith('1/3')", 60, "Repair Replay 1/3")
        clock.speak(page, "score1")
        move(page, "#repair-rows")
        clock.until_done()
        # 2. Two repairs, then 16 fresh cases
        clock.speak(page, "fix1")
        click(page, "#repair-rounding")
        click(page, "#repair-run")
        expect(page, "document.querySelector('#repair-score').textContent.startsWith('2/3')", 60, "Repair Replay 2/3")
        clock.until_done()
        clock.speak(page, "fix2")
        click(page, "#repair-status")
        click(page, "#repair-run")
        expect(page, "document.querySelector('#repair-score').textContent.startsWith('3/3')", 60, "Repair Replay 3/3")
        clock.until_done()
        clock.speak(page, "fresh")
        page.locator("#repair-seed").fill("318")
        click(page, "#repair-fresh")
        expect(page, "document.querySelector('#repair-score').textContent.startsWith('16/16')", 90, "Repair Replay 16/16")
        guard(page, "repair replay")
        clock.until_done(0.4)

        # 3. The claim
        card(page, "Others translate COBOL. Séance proves it.",
             ["The compiled COBOL is the judge, byte for byte.", "325 of 366 NIST COBOL-85 programs match. The 41 that do not are published.",
              "456 tests and 156 browser checks pass."])
        clock.speak(page, "claim", caption=False)
        clock.until_done()

        # 4. The workspace: drop a program
        page.goto(f"http://127.0.0.1:{PORT}/#/")
        page.wait_for_selector("#addBtn")
        overlay(page)
        hide_card(page)
        clock.speak(page, "drop")
        time.sleep(2.5)
        payload = [{"name": "COUNTER.cbl", "b64": base64.b64encode(cobol("COUNTER")).decode()}]
        page.evaluate("""async (items) => { const dt = new DataTransfer();
            for (const it of items) { const bin = Uint8Array.from(atob(it.b64), c => c.charCodeAt(0)); dt.items.add(new File([bin], it.name)); }
            window.dispatchEvent(new DragEvent('drop', { dataTransfer: dt, bubbles: true, cancelable: true })); }""", payload)
        clock.until_done()
        wait_for(page, "document.body.innerText.includes('COUNTER')", 12)
        move(page, "text=What was imported")
        clock.until_done()

        # 5. Loan: a float port is restless and explained; Séance's translation matches
        page.goto(f"http://127.0.0.1:{PORT}/")
        page.wait_for_selector(".side-row >> text=LOAN", timeout=30000)
        overlay(page)
        open_program(page, "LOAN")
        clock.speak(page, "loan1")
        move(page, "#implSel")
        clock.until_done()
        clock.speak(page, "loan2")
        run_saved(page, "migrated.loan_naive", "restless")  # saved sets only: no random runs, so the result comes back in seconds
        expect(page, "document.querySelector('#pCheck .explain')", 20, "the explained difference")
        clock.until_done()
        page.locator("#pCheck .explain").first.scroll_into_view_if_needed()
        move(page, "#pCheck .explain")
        clock.speak(page, "loan3")
        guard(page, "loan restless")
        clock.until_done(0.8)
        page.evaluate("window.scrollTo(0, 0)")
        clock.speak(page, "loan4")
        run_saved(page, "migrated.loan", "matched")
        clock.until_done()
        clock.speak(page, "loan5")
        guard(page, "loan matched")
        clock.until_done()
        page.mouse.move(700, 560, steps=8)  # a small move: the recording only gets new frames when the page repaints
        move(page, "#pCheck >> text=Receipt")
        clock.speak(page, "proof")
        page.mouse.move(760, 600, steps=8)
        clock.until_done()

        # 6. Payroll: mutation testing and Generate Missing Tests
        open_program(page, "PAYROLL")
        key = "payroll|migrated.payroll"
        page.locator("#strengthPanel").scroll_into_view_if_needed()
        if not page.evaluate("'advStrength' in document.body.dataset"):
            click(page, "#strengthPanel > .head")
        if "mutate" in results:  # the real result of the run above, shown the way the page shows its own runs
            page.evaluate("([k, r]) => { S.mutants.set(k, r); afterRunChange('payroll'); }", [key, results["mutate"]])
        time.sleep(0.4)
        page.locator("#strengthPanel").scroll_into_view_if_needed()
        move(page, "#strengthPanel")
        clock.speak(page, "pay1")
        clock.until_done()
        if "gaps" in results:
            page.evaluate("([k, g]) => { S.gaps.set(k, g); if (g.strength) S.mutants.set(k, g.strength); afterRunChange('payroll'); }", [key, results["gaps"]])
            time.sleep(0.4)
            if page.locator(".gaps").count():
                page.locator(".gaps").first.scroll_into_view_if_needed()
                move(page, ".gaps")
        clock.speak(page, "pay2")
        guard(page, "payroll mutation")
        clock.until_done(0.3)

        # 8. Kiro, shown as the real files, then the outro
        card(page, "Built with Kiro", ["Specs first: requirements, design, tasks", "Steering: money in Decimal, the COBOL is the judge",
                                       "Two hooks and a cobol-migrator agent", "An MCP server that runs the original COBOL"], kiro_lines())
        clock.speak(page, "kiro", caption=False)
        clock.until_done()
        card(page, "Séance", ["Open source, MIT licence", "github.com/Foxy9795/seance", "Proof, not promises."])
        clock.speak(page, "outro", caption=False)
        clock.until_done(2.6)
        total = clock.now() - TRIM
        page.close()
        ctx.close()
        b.close()
    print(f"recorded {total:.1f} s after the trim", flush=True)
    if total > HARD_LIMIT:
        raise SystemExit(f"FAIL: {total:.0f} s is over 2:55. Shorten the narration before you upload.")
    if not MIN_SECONDS <= total <= MAX_SECONDS:
        print(f"WARNING: {total:.0f} s is outside the 2:30 to 2:50 target.", flush=True)
    webm = sorted(vid_dir.glob("*.webm"))[-1]
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    cmd = [ff, "-y", "-loglevel", "error", "-ss", str(TRIM), "-i", str(webm)]
    for _, key in clock.marks:
        cmd += ["-i", str(NARR[key][0])]
    delays = ";".join(f"[{i + 1}:a]adelay={max(0, int((t + 0.2 - TRIM) * 1000))}:all=1[a{i}]" for i, (t, _) in enumerate(clock.marks))
    mix = "".join(f"[a{i}]" for i in range(len(clock.marks))) + f"amix=inputs={len(clock.marks)}:normalize=0:dropout_transition=0[aout]"
    cmd += ["-filter_complex", delays + ";" + mix, "-map", "0:v", "-map", "[aout]", "-c:v", "libx264", "-crf", "18", "-preset", "medium",
            "-pix_fmt", "yuv420p", "-r", "30", "-c:a", "aac", "-b:a", "160k", "-t", f"{total:.2f}", str(OUT)]
    subprocess.run(cmd, check=True)

    def stamp(s):
        ms = int(round(max(0.0, s) * 1000))
        return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"

    srt, txt = [], [f"Séance demo narration. Voice: {VOICE_USED}. Times are from the start of the video.", ""]
    for i, (t, key) in enumerate(clock.marks, 1):
        start = t + 0.2 - TRIM
        end = start + NARR[key][1]
        srt += [str(i), f"{stamp(start)} --> {stamp(end)}", S[key][1], ""]
        txt.append(f"[{stamp(start)[:8]} - {stamp(end)[:8]}] ({key}) {S[key][1]}")
    OUT.with_suffix(".srt").write_text("\n".join(srt), encoding="utf-8")
    OUT.with_name(OUT.stem + "-narration.txt").write_text("\n".join(txt) + "\n", encoding="utf-8")
    sheet = OUT.with_name(OUT.stem + "-contact.png")
    subprocess.run([ff, "-y", "-loglevel", "error", "-i", str(OUT), "-vf", "fps=1/5,scale=384:-1,tile=6x6:padding=4:margin=4", "-frames:v", "1", str(sheet)], check=True)
    vol = subprocess.run([ff, "-hide_banner", "-i", str(OUT), "-af", "volumedetect", "-vn", "-f", "null", "-"], capture_output=True, text=True).stderr
    levels = [ln.split("] ", 1)[-1] for ln in vol.splitlines() if "mean_volume" in ln or "max_volume" in ln]
    print(f"saved {OUT} ({OUT.stat().st_size // 1024} KB), {total:.1f} s, 1920x1080, voice {VOICE_USED}; audio {levels}", flush=True)
    print(f"also: {OUT.with_suffix('.srt').name}, {OUT.stem}-narration.txt, {sheet.name}", flush=True)
finally:
    srv.terminate()
    time.sleep(1)
    shutil.rmtree(T, ignore_errors=True)
