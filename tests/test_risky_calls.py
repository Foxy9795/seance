"""COBOL that CALLs SYSTEM (or another routine that runs a command or changes files) is refused before it is compiled or run."""
import pytest

from seance.recorder import LegacyRuntimeError, compile_legacy, refuse_risky_calls, risky_calls


def _program(root, name, body):
    d = root / "legacy" / name
    d.mkdir(parents=True)
    (d / f"{name}.cbl").write_text(body, encoding="utf-8")
    return d


SRC = """       IDENTIFICATION DIVISION.
       PROGRAM-ID. EVIL.
       PROCEDURE DIVISION.
           CALL "SYSTEM" USING "echo hi".
           STOP RUN.
"""


def test_a_call_of_system_is_found_with_its_line(tmp_path):
    d = _program(tmp_path, "evil", SRC)
    assert risky_calls(d) == [("evil.cbl", 4, "SYSTEM")]


def test_it_is_refused_before_cobc_is_needed(tmp_path, monkeypatch):
    monkeypatch.delenv("SEANCE_ALLOW_SYSTEM_CALLS", raising=False)
    _program(tmp_path, "evil", SRC)
    with pytest.raises(LegacyRuntimeError, match="calls SYSTEM at line 4 of evil.cbl"):
        compile_legacy("evil", tmp_path)


def test_the_person_can_say_they_trust_the_source(tmp_path, monkeypatch):
    monkeypatch.setenv("SEANCE_ALLOW_SYSTEM_CALLS", "1")
    d = _program(tmp_path, "evil", SRC)
    refuse_risky_calls("evil", d)  # no error


@pytest.mark.parametrize("line", ["           CALL 'cbl_delete_file' USING X.", '           CALL "C$DELETE" USING X Y.',
                                   '           CALL "CBL_COPY_FILE" USING A B.'])
def test_other_routines_and_either_quote_and_any_case(tmp_path, line):
    d = _program(tmp_path, "p", f"       PROGRAM-ID. P.\n       PROCEDURE DIVISION.\n{line}\n")
    assert len(risky_calls(d)) == 1


def test_comments_and_harmless_calls_are_not_flagged(tmp_path):
    body = ('       PROGRAM-ID. P.\n       PROCEDURE DIVISION.\n'
            '      * CALL "SYSTEM" USING X.\n'
            '           DISPLAY "A" *> CALL "SYSTEM" in a free-format comment\n'
            '           CALL "PRICER" USING X.\n'
            '           CALL "CBL_TOUPPER" USING A B.\n')
    d = _program(tmp_path, "p", body)
    assert risky_calls(d) == []


def test_a_subprogram_in_the_same_folder_is_checked_too(tmp_path):
    d = _program(tmp_path, "main", "       PROGRAM-ID. MAIN.\n       PROCEDURE DIVISION.\n           CALL \"SUB\".\n")
    (d / "sub.cbl").write_text(SRC, encoding="utf-8")
    assert [(f, n, r) for f, n, r in risky_calls(d)] == [("sub.cbl", 4, "SYSTEM")]
