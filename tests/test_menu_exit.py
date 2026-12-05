"""A menu-driven program that only ends on its own exit choice can be imported and checked."""
import tempfile
from pathlib import Path

from seance.cases import exit_choices
from seance.model import load_model
from seance.programs import create_program

MENU = """>>SOURCE FORMAT FREE
identification division.
program-id. MENUDEMO.
data division.
working-storage section.
01 WS-CHOICE pic 99 value 99.
procedure division.
main-para.
    perform until WS-CHOICE = 0
        display "1. Say hello"
        display "00. Exit"
        accept WS-CHOICE
        if WS-CHOICE = 1
            display "hello"
        end-if
    end-perform
    stop run.
"""


def _workspace() -> Path:
    root = Path(tempfile.mkdtemp(prefix="seance_menu_"))
    for d in ("legacy", "migrated", "fixtures"):
        (root / d).mkdir()
    (root / "migrated" / "__init__.py").write_text("")
    return root


def test_the_exit_choice_is_read_from_the_menu_text():
    root = _workspace()
    (root / "legacy" / "menudemo").mkdir()
    (root / "legacy" / "menudemo" / "menudemo.cbl").write_text(MENU, encoding="utf-8")
    assert exit_choices(load_model("menudemo", root)) == ["00"]


def test_a_menu_program_is_imported_instead_of_timing_out():
    root = _workspace()
    result = create_program("menudemo", MENU, {}, root)
    assert result["sets"], "the real COBOL ran on the generated input and its answers were saved"
    assert "hello" in (root / "fixtures" / "menudemo" / "edges" / "console.txt").read_text(encoding="utf-8")
