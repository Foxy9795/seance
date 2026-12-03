"""Turn an exploratory Try Input run into a named, repeatable saved test."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .cases import ENC, Case, pack_file, run_cobol, save_set, set_dir, text_only
from .config import RUN_TIMEOUT
from .recorder import compile_legacy, get_model
from .report import source_sha

TRY_LIMIT = 200


def typed_case(model, files: dict, stdin: list) -> Case:
    """Use the same normalization for exploration and recording."""
    case = Case(stdin=[str(x) for x in stdin][:TRY_LIMIT])
    for f in model.inputs:
        records = [str(x).encode(ENC, errors="replace") for x in files.get(f.assign, [])][:TRY_LIMIT]
        case.records[f.assign] = records
        case.files[f.assign] = pack_file(f, records)
    return case


def save(program: str, label: str, files: dict, stdin: list, source: str, root: Path) -> dict:
    label = label.strip()
    if not label or len(label) > 80 or any(ord(c) < 32 for c in label):
        raise ValueError("Give this test a name of 1 to 80 characters.")
    if not source or source != source_sha(program, root):
        raise ValueError("The COBOL changed after this comparison. Run both versions again before saving.")
    model = get_model(program, root)
    expected_files = {f.assign for f in model.inputs}
    if any(not text_only(f) for f in model.inputs) or set(files) != expected_files:
        raise ValueError("Provide all text inputs, or upload binary input under Test Data.")
    case = typed_case(model, files, stdin)
    payload = {"label": label, "source": source, "files": {k: v.hex() for k, v in case.files.items()}, "stdin": case.stdin}
    key = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()[:20]
    name = "yours-scenario-" + key
    stored = set_dir(program, name, root) / "set.json"
    summary = {"set": name, "label": f"Try Input: {label}"}
    if stored.is_file():
        return {**summary, "created": False}
    expected = run_cobol(compile_legacy(program, root), model, case, RUN_TIMEOUT)
    if source != source_sha(program, root):
        raise ValueError("The COBOL changed while recording this test. Run both versions again.")
    if expected.error:
        raise ValueError(f"COBOL did not complete, so no test was saved: {expected.error}")
    try:
        save_set(program, name, case, expected, summary["label"], root, replace=False, source_hash=source)
    except FileExistsError as exc:
        if stored.is_file():
            return {**summary, "created": False}
        raise ValueError("This test is already being saved. Check Test Data before trying again.") from exc
    return {**summary, "created": True}
