"""Build a portable, metadata-only handoff from workspace summaries."""
from __future__ import annotations

from collections import Counter
from datetime import datetime, timezone
import re
import unicodedata


def _cell(value: object) -> str:
    """Keep untrusted display names in one inert Markdown table cell."""
    if not isinstance(value, str):
        return ""
    value = " ".join(value.split())
    value = "".join(ch for ch in value if not unicodedata.category(ch).startswith("C"))[:100]
    # Encode Markdown/HTML syntax and colon/slash/at-sign autolink punctuation.
    return "".join(ch if ch.isalnum() or ch == " " else f"&#{ord(ch)};" for ch in value)


def _num(value: object) -> str:
    return f"{value:,}" if type(value) is int and value >= 0 else "—"


def _primary(program: dict) -> dict:
    implementations = program.get("implementations") or []
    return next((i for i in implementations if i.get("role") in {"yours", "job"}),
                implementations[0] if implementations else {})


def _readiness(program: dict, impl: dict, last: dict) -> tuple[str, str]:
    job = program.get("kind") == "job"
    if program.get("error"):
        return "Blocked", ("Open the job and resolve the missing or unsupported steps." if job
                           else "Open the program and resolve the import or analysis error.")
    if not impl or impl.get("role") == "naive":
        return "Needs Python", "Generate or add the Python migration before checking."
    if not program.get("sets"):
        return "Needs test data", ("Record the job inputs and expected results." if job
                                   else "Record expected output or add a representative case in Test Data.")
    if not last:
        return "Not checked", "Run a full check to establish a baseline."
    if last.get("current") is not True:
        allowed = ("COBOL", "Python", "Test data")
        changed = [field for field in allowed if field in (last.get("changed") or [])]
        note = "Changed: " + ", ".join(changed) + ". " if changed else ""
        action = "Refresh the saved evidence, then rerun the full check." if "COBOL" in changed else "Rerun the full check."
        return "Out of date", note + action
    if last.get("matched") is False:
        return "Current mismatch", "Open Check and inspect the first difference."
    if last.get("matched") is not True:
        return "Not checked", "Run a full check to establish a baseline."
    if last.get("saved_only") is True:
        return "Saved tests match", "Run a full check for new generated inputs where supported."
    return "Current match", "Review test coverage before relying on this result."


def workspace_markdown(programs: list[dict]) -> str:
    """Summarize only safe metadata; never include source, inputs, or diff text."""
    generated_at = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [
        "# Séance workspace handoff",
        "",
        f"Exported {generated_at}. Snapshot of the primary Python for each program and the check for each batch job.",
        "Includes readiness and check counts only; no program source, raw records, or output values.",
        "A match is evidence for the checked inputs, not a guarantee for every possible input.",
        "",
    ]
    if not programs:
        return "\n".join(lines + ["No programs or jobs yet. Add a program to start.", ""])

    rows = []
    counts: Counter[str] = Counter()
    for program in programs:
        impl = _primary(program)
        last = impl.get("last_check") or {}
        status, action = _readiness(program, impl, last)
        counts[status] += 1
        title = _cell(program.get("title")) or _cell(program.get("name")) or "Untitled"
        kind = "JCL job" if program.get("kind") == "job" else "Program"
        if program.get("sample"):
            kind += " (sample)"
        # Don't let an invalid or stale verdict present itself as current proof. Counts
        # from a previous check are similarly omitted instead of conflating them with
        # the saved sets currently in the workspace.
        current = status in {"Current match", "Current mismatch", "Saved tests match"}
        date = last.get("checked_at")
        date = date if current and isinstance(date, str) and re.fullmatch(r"\d{4}-\d{2}-\d{2} \d{2}:\d{2} UTC", date) else "—"
        rows.append((
            status, title, kind, str(len(program.get("sets") or [])),
            _num(last.get("compared")) if current else "—",
            _num(last.get("random_runs")) if current else "—",
            date, action,
        ))

    priorities = (
        "Blocked", "Current mismatch", "Out of date", "Needs Python", "Needs test data",
        "Not checked", "Saved tests match", "Current match",
    )
    lines.extend(["## Readiness at a glance", ""])
    for status in priorities:
        if counts[status]:
            lines.append(f"- {status}: {counts[status]}")
    lines.extend([
        "",
        "## Next steps by program or job",
        "",
        "Saved sets counts what is in the workspace now. Output items and generated runs describe the latest current check only.",
        "",
        "| Program or job | Kind | Readiness | Saved sets | Output items compared | Generated runs | Checked (UTC) | Next step |",
        "| --- | --- | --- | ---: | ---: | ---: | --- | --- |",
    ])
    for status, title, kind, saved, items, generated, date, action in sorted(rows, key=lambda r: (priorities.index(r[0]), r[1].casefold())):
        lines.append(f"| {title} | {kind} | {status} | {saved} | {items} | {generated} | {date} | {action} |")
    return "\n".join(lines + [""])
