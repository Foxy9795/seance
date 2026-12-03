"""Compare existing artifacts locally and produce a redacted, reproducible receipt."""
from __future__ import annotations

from hashlib import sha256

from . import compose_lab, format_lab

_LIMIT = 60
_TYPES = {type(None): "null", bool: "boolean", int: "integer", float: "decimal",
          str: "string", list: "list", dict: "object"}
_SCOPE = "Parsed data values and types only. Comments, formatting and schema constraints are not compared."
_COMPOSE_SCOPE = "Mapped Compose structure only. Docker and Kubernetes were not run."


def _location(path, key):
    return path + "/" + str(key).replace("~", "~0").replace("/", "~1")


def _display(value):
    if type(value) in (dict, list):
        return f"{_TYPES[type(value)]} ({len(value)} entries)"
    value = repr(value)
    return value if len(value) <= 170 else value[:167] + "..."


def _diff(first, second):
    rows = []
    total = 0

    def report(path, change, before, after):
        nonlocal total
        total += 1
        if len(rows) < _LIMIT:
            rows.append({"path": path[:499] + "…" if len(path) > 500 else path,
                         "change": change, "before": before, "after": after})

    def visit(a, b, path=""):
        kind = type(a)
        if kind is not type(b):
            report(path, "Type changed", f"{_TYPES[kind]}: {_display(a)}", f"{_TYPES[type(b)]}: {_display(b)}")
        elif kind is dict:
            for key in sorted(a.keys() | b.keys()):
                child = _location(path, key)
                if key not in b:
                    report(child, "Removed", _display(a[key]), None)
                elif key not in a:
                    report(child, "Added", None, _display(b[key]))
                else:
                    visit(a[key], b[key], child)
        elif kind is list:
            for key in range(max(len(a), len(b))):
                child = _location(path, key)
                if key >= len(b):
                    report(child, "Removed", _display(a[key]), None)
                elif key >= len(a):
                    report(child, "Added", None, _display(b[key]))
                else:
                    visit(a[key], b[key], child)
        elif not format_lab._same(a, b):
            report(path, "Value changed", _display(a), _display(b))

    visit(first, second)
    return total, rows


def review(source, target, baseline, candidate):
    if (source, target) == ("kubernetes", "compose"):
        expected, actual = compose_lab.comparison_models(baseline, candidate)
        scope = _COMPOSE_SCOPE
    elif source in {"json", "yaml", "toml"} and target in {"json", "yaml", "toml"}:
        expected = format_lab.parse(source, baseline)
        actual = format_lab.parse(target, candidate)
        scope = _SCOPE
    else:
        raise FormatEvidenceError("Choose two data formats, or Kubernetes and Docker Compose.")
    total, rows = _diff(expected, actual)
    receipt = {"schema": "seance.artifact-evidence.v1", "source_format": source, "candidate_format": target,
               "scope": scope, "matched": total == 0, "differences": total,
               "source_sha256": sha256(baseline.encode("utf-8")).hexdigest(),
               "candidate_sha256": sha256(candidate.encode("utf-8")).hexdigest()}
    return {"receipt": receipt, "changes": rows, "omitted": total - len(rows)}


class FormatEvidenceError(ValueError):
    """The requested artifact pairing is not supported."""
