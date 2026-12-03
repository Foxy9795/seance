from seance.handoff import workspace_markdown


def entry(title, *impls, **extra):
    return {"title": title, "name": "program", "sets": [{"label": "PRIVATE-RAW-INPUT"}],
            "implementations": list(impls), **extra}


def check(role="yours", **last):
    return {"role": role, "last_check": last or None}


def row(report, title):
    return next(line for line in report.splitlines() if line.startswith(f"| {title} |"))


def test_workspace_handoff_handles_readiness_and_evidence_without_raw_payloads():
    report = workspace_markdown([
        entry("Settled", check("naive", current=True, matched=False),
              check(current=True, matched=True, checked_at="2026-12-02 21:35 UTC", compared=37, random_runs=8)),
        entry("Scheduled", check("job", current=True, matched=True, saved_only=True, compared=14, random_runs=0), kind="job"),
        entry("Changed", check(current=False, matched=True, changed=["COBOL", "PRIVATE-DETAIL"], compared=999, random_runs=456)),
        entry("Fault", check(current=True, matched=True), error="C:/PRIVATE-USER/SECRET.cob"),
        entry("New Python", check()),
        entry("New Program"),
        entry("Mismatch", check(current=True, matched=False, compared=1, random_runs=5), sample=True),
    ])
    assert "| Current match | 1 | 37 | 8 | 2026-12-02 21:35 UTC |" in row(report, "Settled")
    assert "| JCL job | Saved tests match | 1 | 14 | 0 |" in row(report, "Scheduled")
    assert "| Out of date | 1 | — | — | — | Changed: COBOL." in row(report, "Changed")
    assert "| Not checked |" in row(report, "New Python")
    assert "| Needs Python |" in row(report, "New Program")
    assert "| Program (sample) | Current mismatch |" in row(report, "Mismatch")
    assert "| Blocked |" in row(report, "Fault")
    assert "PRIVATE" not in report
    assert "999" not in report
    assert "456" not in report


def test_workspace_handoff_treats_names_as_inert_single_cells():
    raw = "a|b\n# heading <script>[click](https://example.com) \u202e"
    report = workspace_markdown([entry(raw, check(current=True, matched=True))])
    assert "<script>" not in report and "\n# heading" not in report
    assert "https://" not in report and "\u202e" not in report
    program_row = next(line for line in report.splitlines() if line.startswith("| a&#124;b"))
    assert program_row.count("|") == 9
    assert "&#60;script&#62;" in program_row


def test_empty_handoff_is_explicit():
    assert "No programs or jobs yet" in workspace_markdown([])
