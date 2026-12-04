"""Polish a demo take made by scripts/record_demo.py: close-ups on the results, shorter waits, and YouTube loudness.

Reads the take (.mp4 with its .srt and -narration.txt) and writes a new .mp4, .srt, narration text and contact sheet.
Nothing on screen is added or changed. A close-up crops the 1920x1080 frame and scales it back up; it starts and ends on
a frame where the page itself changes (a result appears, the page scrolls), so each cut lands on a change. The cuts take
out silent seconds while a check runs: the same spinner shows on both sides. The audio is normalised to -14 LUFS with
a true peak of -1.5 dBTP (two-pass EBU R128), the level YouTube plays at, and the video fades in and out.

The times and crops are for take 21 of 2026-12-04. For another take, check them against its .srt and the scene changes
that --scenes prints.

    python scripts/polish_demo.py --src <take>.mp4 --out <polished>.mp4
"""
from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path

import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()
FPS = 30

# Close-ups: (first frame, first frame after it, crop x, y, width, height), times in seconds of the take, pixels of its
# 1920x1080 frame. Every crop is 16:9, keeps the caption, and cuts no line of text.
CLOSEUPS = [
    (9.633, 34.033, 400, 368, 1266, 712),     # Repair Replay: the repairs, the live score, 16 fresh cases; the claim card follows
    (73.567, 90.333, 372, 307, 1374, 773),    # Spirit restless: the field, its PIC, the bytes and the cause
    (101.367, 115.333, 368, 466, 1092, 614),  # Spirit matched and the receipt with its hashes
    (117.233, 127.500, 372, 330, 1333, 750),  # payroll: the mutation table
    (127.500, 138.567, 372, 244, 1488, 836),  # what Generate Missing Tests found; the Kiro card follows
]
# Silent seconds while a check runs (the narration has ended and the result has not appeared), taken out.
CUTS = [(70.333, 72.767), (95.400, 99.367)]
MIN_SECONDS, MAX_SECONDS = 150.0, 170.0  # 2:30 to 2:50


def edge(t: float) -> float:
    """The boundary just before the frame at time t, half a frame early, so trims never split a frame."""
    return (round(t * FPS) - 0.5) / FPS


def run(args: list[str]) -> str:
    return subprocess.run([FF, "-hide_banner", *args], capture_output=True, text=True, encoding="utf-8", errors="replace").stderr


def duration(path: Path) -> float:
    m = re.search(r"Duration: (\d+):(\d+):(\d+\.\d+)", run(["-i", str(path)]))
    if not m:
        raise SystemExit(f"cannot read the duration of {path}")
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3])


def segments(total: float) -> list[tuple[float, float, tuple | None]]:
    """(start, end, crop or None) pieces of the take that are kept, in order."""
    cuts = [(edge(a), edge(b)) for a, b in CUTS]
    marks = {0.0, total}
    for s, e, *_ in CLOSEUPS:
        marks |= {edge(s), edge(e)}
    for a, b in cuts:
        marks |= {a, b}
    points = sorted(m for m in marks if 0.0 <= m <= total)
    out = []
    for a, b in zip(points, points[1:]):
        mid = (a + b) / 2
        if b - a < 0.5 / FPS or any(ca <= mid < cb for ca, cb in cuts):
            continue
        crop = next((c[2:] for c in CLOSEUPS if edge(c[0]) <= mid < edge(c[1])), None)
        out.append((a, b, crop))
    return out


def shift(t: float) -> float:
    """Where a time in the take lands after the cuts."""
    out = t
    for a, b in ((edge(a), edge(b)) for a, b in CUTS):
        if t >= b:
            out -= b - a
        elif t > a:
            out -= t - a
    return out


def stamp(s: float) -> str:
    ms = int(round(max(0.0, s) * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def seconds(st: str) -> float:
    h, m, rest = st.strip().split(":")
    s, ms = rest.split(",")
    return int(h) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000


def graph(segs, loud: str) -> tuple[str, float]:
    n = len(segs)
    parts = [f"[0:v]split={n}" + "".join(f"[vs{j}]" for j in range(n)), f"[0:a]asplit={n}" + "".join(f"[as{j}]" for j in range(n))]
    for j, (a, b, crop) in enumerate(segs):
        v = f"[vs{j}]trim=start={a:.4f}:end={b:.4f},setpts=PTS-STARTPTS"
        if crop:
            x, y, w, h = crop
            if abs(w / h - 16 / 9) > 0.01 or x + w > 1920 or y + h > 1080:
                raise SystemExit(f"crop {crop} is not a 16:9 crop inside the frame")
            v += f",crop={w}:{h}:{x}:{y},scale=1920:1080:flags=lanczos"
        parts.append(v + f",setsar=1,format=yuv420p[vt{j}]")
        parts.append(f"[as{j}]atrim=start={a:.4f}:end={b:.4f},asetpts=PTS-STARTPTS[at{j}]")
    parts.append("".join(f"[vt{j}][at{j}]" for j in range(n)) + f"concat=n={n}:v=1:a=1[vc][ac]")
    new = sum(b - a for a, b, _ in segs)
    parts.append(f"[vc]fade=t=in:st=0:d=0.4,fade=t=out:st={new - 0.8:.3f}:d=0.8[vout]")
    parts.append(f"[ac]{loud},aresample=48000,afade=t=in:st=0:d=0.3,afade=t=out:st={new - 0.8:.3f}:d=0.8[aout]")
    return ";".join(parts), new


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--src", type=Path, required=True, help="the take from record_demo.py")
    ap.add_argument("--out", type=Path, required=True)
    ap.add_argument("--scenes", action="store_true", help="print the take's scene changes and stop")
    a = ap.parse_args()
    src, out = a.src.resolve(), a.out.resolve()
    if a.scenes:
        log = run(["-nostats", "-i", str(src), "-an", "-vf", "select='gt(scene,0.02)',metadata=print", "-f", "null", "-"])
        for t, sc in re.findall(r"pts_time:([\d.]+)[^\n]*\n[^\n]*lavfi\.scene_score=([\d.]+)", log):
            print(f"{float(t):8.3f}  {float(sc):.3f}")
        return
    if src == out:
        raise SystemExit("--out must not be the take itself")
    total = duration(src)
    segs = segments(total)
    new_total = sum(b - a for a, b, _ in segs)
    if not MIN_SECONDS <= new_total <= MAX_SECONDS:
        raise SystemExit(f"the polished video would run {new_total:.1f} s, outside 2:30 to 2:50")

    target = "I=-14:TP=-1.5:LRA=11"
    first = run(["-nostats", "-i", str(src), "-vn", "-af", f"loudnorm={target}:print_format=json", "-f", "null", "-"])
    m = json.loads(re.findall(r"\{[^{}]+\}", first)[-1])
    loud = (f"loudnorm={target}:measured_I={m['input_i']}:measured_TP={m['input_tp']}:measured_LRA={m['input_lra']}"
            f":measured_thresh={m['input_thresh']}:offset={m['target_offset']}:linear=true")
    print(f"take: {total:.2f} s, {m['input_i']} LUFS, true peak {m['input_tp']} dBTP; {len(segs)} pieces, "
          f"{sum(1 for s in segs if s[2])} of them close-ups; {new_total:.2f} s after the cuts", flush=True)

    fg, new_total = graph(segs, loud)
    out.parent.mkdir(parents=True, exist_ok=True)
    log = run(["-y", "-loglevel", "error", "-i", str(src), "-filter_complex", fg, "-map", "[vout]", "-map", "[aout]",
               "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-r", str(FPS),
               "-c:a", "aac", "-b:a", "192k", "-ac", "2", "-movflags", "+faststart", str(out)])
    if not out.is_file() or out.stat().st_size < 100_000:
        raise SystemExit(f"ffmpeg failed:\n{log[-2000:]}")

    cues = []
    srt_in = src.with_suffix(".srt")
    if srt_in.is_file():
        blocks = [b for b in re.split(r"\n\s*\n", srt_in.read_text(encoding="utf-8").strip()) if b.strip()]
        rows = []
        for i, block in enumerate(blocks, 1):
            lines = block.splitlines()
            t0, t1 = (seconds(x) for x in lines[1].split("-->"))
            cues.append((shift(t0), shift(t1)))
            rows += [str(i), f"{stamp(shift(t0))} --> {stamp(shift(t1))}", *lines[2:], ""]
        out.with_suffix(".srt").write_text("\n".join(rows), encoding="utf-8")
    nar_in = src.with_name(src.stem + "-narration.txt")
    if nar_in.is_file() and cues:
        rows, i = [], 0
        for row in nar_in.read_text(encoding="utf-8").splitlines():
            m2 = re.match(r"\[[\d:]+ - [\d:]+\] (.*)", row)
            if m2 and i < len(cues):
                row = f"[{stamp(cues[i][0])[:8]} - {stamp(cues[i][1])[:8]}] {m2[1]}"
                i += 1
            rows.append(row)
        out.with_name(out.stem + "-narration.txt").write_text("\n".join(rows) + "\n", encoding="utf-8")
    sheet = out.with_name(out.stem + "-contact.png")
    run(["-y", "-loglevel", "error", "-i", str(out), "-vf", "fps=1/5,scale=384:-1,tile=6x6:padding=4:margin=4", "-frames:v", "1", str(sheet)])

    check = run(["-nostats", "-i", str(out), "-vn", "-af", "ebur128=peak=true", "-f", "null", "-"])
    summary = re.findall(r"^\s+(I|Peak):\s+(-?[\d.]+) (LUFS|dBFS)", check, re.M)
    print(f"saved {out.name} ({out.stat().st_size // 1024} KB), {duration(out):.2f} s; "
          + ", ".join(f"{k} {v} {u}" for k, v, u in summary), flush=True)
    print(f"also: {out.with_suffix('.srt').name}, {out.stem}-narration.txt, {sheet.name}", flush=True)


if __name__ == "__main__":
    main()
