"""Preserve the exact generated inputs behind a random mismatch, separately from public reports."""

from __future__ import annotations

import base64
import hashlib
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import TYPE_CHECKING

from .cases import Case, _units, run_cobol, save_set, set_dir
from .config import RUN_TIMEOUT
from .recorder import compile_legacy, get_model
from .report import source_sha

if TYPE_CHECKING:
    from .verify import Report


class UnavailableCapture(ValueError):
    """The latest check no longer provides the input requested by the browser."""


def _path(program: str, implementation: str, root: Path) -> Path:
    return root / "build" / "reports" / "random-cases" / program / (implementation.replace(".", "_") + ".json")


def _key(payload: dict) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()).hexdigest()[:24]


def update_capture(report: Report, root: Path) -> None:
    path = _path(report.program, report.implementation, root)
    case, source = report.random_case, report.random_case_source
    if report.random_failure:
        report.random_failure.pop("save_key", None)
    if case is None or not report.random_failure or not source or source != source_sha(report.program, root):
        path.unlink(missing_ok=True)
        return
    payload = {"program": report.program, "source": source, "stdin": case.stdin,
               "files": {name: base64.b64encode(data).decode("ascii") for name, data in case.files.items()}}
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as temp:
        tmp = Path(temp.name)
        try:
            json.dump(payload, temp)
        except Exception:
            temp.close()
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)
    report.random_failure["save_key"] = _key(payload)


def promote(program: str, implementation: str, key: str, root: Path) -> dict:
    try:
        payload = json.loads(_path(program, implementation, root).read_text(encoding="utf-8"))
    except (FileNotFoundError, json.JSONDecodeError) as exc:
        raise UnavailableCapture("That random input is no longer available. Run a new full check.") from exc
    if payload.get("program") != program or _key(payload) != key:
        raise UnavailableCapture("A newer check replaced this input. Reload the Check tab.")
    source = payload["source"]
    if not source or source != source_sha(program, root):
        raise UnavailableCapture("The COBOL changed after the check. Run a new full check before saving this input.")
    name = "regression-" + key
    label = f"Regression: random failure ({key[:8]})"
    complete = set_dir(program, name, root) / "set.json"
    if complete.is_file():
        return {"set": name, "label": label, "created": False}
    model = get_model(program, root)
    files = {n: base64.b64decode(data, validate=True) for n, data in payload["files"].items()}
    case = Case(files=files, stdin=payload["stdin"],
                records={f.assign: _units(f, files[f.assign]) for f in model.inputs if f.assign in files})
    result = run_cobol(compile_legacy(program, root), model, case, RUN_TIMEOUT)
    if source != source_sha(program, root):
        raise UnavailableCapture("The COBOL changed while recording this input. Run a new full check.")
    try:
        save_set(program, name, case, result, label, root, replace=False, source_hash=source)
    except FileExistsError as exc:
        if complete.is_file():
            return {"set": name, "label": label, "created": False}
        raise UnavailableCapture("This regression is already being saved. Check Test Data before trying again.") from exc
    return {"set": name, "label": label, "created": True}
