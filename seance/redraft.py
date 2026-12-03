"""Prepare and apply a Python replacement without silently overwriting unseen edits."""

from __future__ import annotations

from dataclasses import dataclass
from difflib import unified_diff
import hashlib
from itertools import islice
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import RLock

from .report import source_sha
from .translate import Unsupported, translate

_DIFF_LINES = 500
_DIFF_SCAN_LINES = 6000
_DIFF_LINE_WIDTH = 1200
_PYTHON_WRITE = RLock()


class DraftError(ValueError):
    pass


class StaleDraft(DraftError):
    pass


@dataclass(frozen=True)
class Draft:
    original: bytes
    existed: bool
    replacement: bytes
    fingerprint: str
    gaps: list[dict]
    statements: int | None


def _target(program: str, root: Path) -> Path:
    from .programs import validate_name

    validate_name(program)
    return root / "migrated" / f"{program}.py"


def _text(data: bytes) -> str:
    return data.decode("utf-8-sig").replace("\r\n", "\n").replace("\r", "\n")


def _prepare(program: str, root: Path, mode: str, target: Path) -> Draft:
    existed = target.is_file()
    original = target.read_bytes() if existed else b""
    source = source_sha(program, root) if mode == "translate" else None
    if mode == "restore":
        backup = target.with_suffix(".py.bak")
        if not backup.is_file():
            raise DraftError("There is no previous Python backup for this program.")
        replacement, gaps, statements = backup.read_bytes(), [], None
    else:
        try:
            tr = translate(program, root)
        except Unsupported as exc:
            raise DraftError(f"{exc} The current Python was not changed.") from exc
        replacement, gaps, statements = tr.code.encode("utf-8"), tr.unsupported, tr.statements
        if source != source_sha(program, root):
            raise StaleDraft("The COBOL changed while preparing the draft. Open a fresh preview.")
    try:
        compile(_text(replacement), str(target), "exec")
    except (SyntaxError, UnicodeError) as exc:
        raise DraftError(f"This draft is not valid Python: {exc}") from exc
    h = hashlib.sha256()
    for part in (mode.encode(), program.encode(), (source or "").encode(), bytes([existed]), original, replacement):
        h.update(len(part).to_bytes(8, "big"))
        h.update(part)
    return Draft(original, existed, replacement, h.hexdigest(), gaps, statements)


def preview(program: str, root: Path, mode: str) -> dict:
    target = _target(program, root)
    with _PYTHON_WRITE:
        draft = _prepare(program, root, mode, target)
    old, new = _text(draft.original), _text(draft.replacement)
    unchanged = old == new
    before, after = old.splitlines(), new.splitlines()
    scan_cut = max(len(before), len(after)) > _DIFF_SCAN_LINES
    diff = unified_diff(before[:_DIFF_SCAN_LINES], after[:_DIFF_SCAN_LINES], fromfile="Current Python",
                        tofile="Previous backup" if mode == "restore" else "New translation", lineterm="")
    rows = list(islice(diff, _DIFF_LINES + 1))
    clipped = scan_cut or len(rows) > _DIFF_LINES or any(len(row) > _DIFF_LINE_WIDTH for row in rows)
    return {"fingerprint": draft.fingerprint, "unchanged": unchanged,
            "diff": [r[:_DIFF_LINE_WIDTH] + ("…" if len(r) > _DIFF_LINE_WIDTH else "") for r in rows[:_DIFF_LINES]],
            "truncated": clipped, "gaps": draft.gaps, "statements": draft.statements,
            "backup_available": target.with_suffix(".py.bak").is_file()}


def check(program: str, root: Path, mode: str, fingerprint: str) -> dict:
    """Replay saved evidence against this exact draft in the check subprocess."""
    from contextlib import redirect_stdout
    from io import StringIO
    from types import ModuleType

    from .cases import set_names
    from .recorder import get_model
    from .report import _evidence
    from .verify import replay_sets

    if mode not in ("translate", "restore"):
        raise DraftError("Unknown draft mode.")
    target = _target(program, root)
    source, evidence = source_sha(program, root), _evidence(program, root)
    draft = _prepare(program, root, mode, target)
    if draft.fingerprint != fingerprint:
        raise StaleDraft("The Python, COBOL, or backup changed after this preview. Open a fresh preview.")
    if not set_names(program, root):
        return {"status": "no-evidence", "sets": [], "diffs": [], "compared": 0}

    module = ModuleType(f"migrated.{program}")
    module.__file__ = str(target)
    try:
        # User Python can print during import. Keep the CLI's JSON stream clean.
        with redirect_stdout(StringIO()):
            exec(compile(_text(draft.replacement), str(target), "exec"), module.__dict__)
    except Exception as exc:
        raise DraftError(f"The draft could not be loaded: {type(exc).__name__}: {exc}") from exc
    model = get_model(program, root)
    with redirect_stdout(StringIO()):
        sets, diffs = replay_sets(program, module, model, root)
    if source != source_sha(program, root) or evidence != _evidence(program, root):
        raise StaleDraft("The COBOL or saved test data changed during the check. Run it again.")
    if target.is_file() != draft.existed or (draft.existed and target.read_bytes() != draft.original):
        raise StaleDraft("The saved Python changed during the check. Open a fresh preview.")
    if mode == "restore" and target.with_suffix(".py.bak").read_bytes() != draft.replacement:
        raise StaleDraft("The previous backup changed during the check. Open a fresh preview.")
    status = "outdated" if any(s.get("stale") for s in sets) else "different" if any(s["differing"] for s in sets) else "matched"
    if not sets:
        status = "no-evidence"
    return {"status": status, "sets": sets, "diffs": diffs[:6], "compared": sum(s["compared"] for s in sets)}


def _write(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = None
    try:
        with NamedTemporaryFile(dir=path.parent, delete=False) as f:
            tmp = Path(f.name)
            f.write(data)
        os.replace(tmp, path)
    finally:
        if tmp is not None:
            tmp.unlink(missing_ok=True)


def save_python(path: Path, code: str) -> None:
    with _PYTHON_WRITE:
        _write(path, code.encode("utf-8"))


def apply(program: str, root: Path, mode: str, fingerprint: str) -> dict:
    target = _target(program, root)
    with _PYTHON_WRITE:
        draft = _prepare(program, root, mode, target)
        if draft.fingerprint != fingerprint:
            raise StaleDraft("The Python, COBOL, or backup changed after this preview. Open a fresh preview.")
        if _text(draft.original) == _text(draft.replacement):
            return {"changed": False, "gaps": draft.gaps, "statements": draft.statements}
        exists = target.is_file()
        current = target.read_bytes() if exists else b""
        if exists != draft.existed or current != draft.original:
            raise StaleDraft("The Python changed while preparing the replacement. Open a fresh preview.")
        backup = target.with_suffix(".py.bak")
        previous_backup = backup.read_bytes() if backup.is_file() else None
        if target.is_file():
            _write(backup, draft.original)
        try:
            _write(target, draft.replacement)
        except OSError:
            if previous_backup is not None:
                _write(backup, previous_backup)
            else:
                backup.unlink(missing_ok=True)
            raise
    return {"changed": True, "gaps": draft.gaps, "statements": draft.statements}
