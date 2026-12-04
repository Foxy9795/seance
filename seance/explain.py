"""Explain the first differing field of an output record in COBOL terms, and name the cause only when the bytes show it.

For one record the COBOL wrote and the Python wrote, find the first field whose bytes differ (through the record layout:
FD, WORKING-STORAGE, copybooks), and report its name, PIC, USAGE, offset, both byte strings and both decoded values.
Classes: Rounding, Sign, Spaces vs zeros, Packed-decimal decode, Truncation, Encoding. Anything else is "Unclassified".
The explanation never changes a verdict: the compiled COBOL's bytes stay the judge.
"""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation
from pathlib import Path

from .codec import ENC, decode
from .layout import Item, leaves

USAGE_NAMES = {"display": "DISPLAY", "packed": "COMP-3", "binary": "COMP", "native": "COMP-5", "float": "COMP-1",
               "double": "COMP-2", "index": "INDEX"}
CLASSES = ("Rounding", "Sign", "Spaces vs zeros", "Packed-decimal decode", "Truncation", "Size error or overflow", "Encoding",
           "Unclassified")


def _spec(it: Item) -> tuple:
    return (it.kind, it.usage, it.digits, it.scale, it.signed, it.sign, it.pic, it.size, it.justified, it.blank_zero)


def pic_text(pic: str) -> str:
    """The PIC the way people write it: 999999V99 -> 9(6)V99."""
    return re.sub(r"([9XAZ*])\1{3,}", lambda m: f"{m.group(1)}({len(m.group(0))})", pic)


def _show(data: bytes) -> str:
    return "".join(ch if 32 <= ord(ch) < 127 or 160 <= ord(ch) < 256 else "·" for ch in data.decode(ENC))


def _packed_ok(data: bytes) -> bool:
    """Every nibble a digit, the last one a sign (C, D or F)."""
    h = data.hex()
    return bool(h) and all(c in "0123456789" for c in h[:-1]) and h[-1] in "cdf"


def _number(it: Item, raw: bytes) -> Decimal | None:
    """The value as a number, or None when the bytes do not hold one the field can show."""
    if it.kind == "num":
        if it.usage == "packed" and not _packed_ok(raw):
            return None
        if it.usage == "display" and not raw.strip(b" "):
            return None
        try:
            return decode(_spec(it), raw)
        except (ValueError, InvalidOperation, ArithmeticError):
            return None
    if it.kind == "edited":
        text = raw.decode(ENC)
        digits = "".join(c for c in text if c.isdigit())
        if not digits:
            return None
        v = Decimal(int(digits)).scaleb(-it.scale)
        return -v if ("-" in text or "CR" in text or "DB" in text) else v
    return None


def rounded_lines(source: Path | None) -> list[int]:
    """Line numbers of the COBOL source that use ROUNDED (comment lines skipped)."""
    if source is None or not Path(source).is_file():
        return []
    out = []
    for n, line in enumerate(Path(source).read_text(encoding="latin-1", errors="replace").splitlines(), 1):
        if len(line) > 6 and line[6] in "*/":
            continue
        if re.search(r"\bROUNDED\b", line.split("*>")[0], re.IGNORECASE):
            out.append(n)
    return out


def _side(raw: bytes, value) -> dict:
    return {"hex": raw.hex(" ").upper(), "text": _show(raw), "value": format(value, "f") if isinstance(value, Decimal) else _show(raw)}


def classify(it: Item, cobol: bytes, python: bytes, rounded: list[int]) -> tuple[str, str]:
    """(class, reason). The reason names the evidence; with no evidence the class is Unclassified."""
    width = len(cobol)
    if it.kind == "num" and it.usage == "packed" and (not _packed_ok(cobol) or not _packed_ok(python)):
        bad = "Python" if not _packed_ok(python) else "COBOL"
        return "Packed-decimal decode", (f"The {bad} bytes are not valid packed decimal (COMP-3 needs a digit in every nibble and "
                                         f"a C, D or F sign nibble at the end).")
    blank = b" " * width
    for a, b, a_name, b_name in ((cobol, python, "COBOL", "Python"), (python, cobol, "Python", "COBOL")):
        if a == blank and b != blank and (b.strip(b"0") == b"" or _number(it, b) == 0):
            return "Spaces vs zeros", f"The {a_name} wrote spaces where the {b_name} wrote zero."
    ev, av = _number(it, cobol), _number(it, python)
    if ev is not None and av is not None and ev != av:
        if abs(ev) == abs(av):
            return "Sign", f"Same digits, opposite sign: COBOL {format(ev, 'f')}, Python {format(av, 'f')}."
        unit = Decimal(1).scaleb(-it.scale)
        if it.scale > 0 and abs(ev - av) == unit:
            where = (f"The COBOL source uses ROUNDED at line{'s' if len(rounded) > 1 else ''} {', '.join(map(str, rounded[:6]))}."
                     if rounded else "The COBOL source does not use ROUNDED, so it truncates extra decimals.")
            return "Rounding", (f"The values differ by one unit in the last decimal place ({format(unit, 'f')}). {where} "
                                "COBOL ROUNDED rounds half away from zero, which is Decimal ROUND_HALF_UP; a float or a different "
                                "rounding step in the Python gives this.")
        scaled_e, scaled_a = int(abs(ev).scaleb(it.scale)), int(abs(av).scaleb(it.scale))
        small, big = sorted((scaled_e, scaled_a))
        if small and (ev >= 0) == (av >= 0):
            for k in range(1, 19):
                if big >= 10 ** k and big % 10 ** k == small:
                    cut = "COBOL" if scaled_e == small else "Python"
                    return "Truncation", (f"The {cut} value keeps only the low-order digits of the other; high-order digits were "
                                          f"dropped, as COBOL does when a value does not fit its field (no ON SIZE ERROR).")
    if it.kind in ("alpha", "group") and len(cobol) == len(python):
        positions = [i for i in range(width) if cobol[i] != python[i]]
        if positions and all(cobol[i] >= 0x80 or python[i] >= 0x80 for i in positions):
            return "Encoding", "Only characters outside plain ASCII differ, so one side wrote them in another code page."
    return "Unclassified", "No rule matched these bytes; compare them directly."


def _overflow(it: Item, cobol: bytes, python_from_field: bytes) -> str | None:
    """The Python wrote a value with more digits than the field holds, so its digits (and every later field) moved right.
    Evidence: the Python digits, read k bytes wider, end in exactly the digits the COBOL kept, and start with a non-zero digit."""
    if it.kind != "num" or it.usage != "display" or it.sign not in ("none", "leading_sep"):
        return None
    lead = 1 if it.sign == "leading_sep" else 0
    digits = cobol[lead:]
    if not digits.isdigit() or (lead and cobol[:1] != python_from_field[:1]):
        return None
    n = len(digits)
    for k in (1, 2, 3):
        wide = python_from_field[lead:lead + n + k]
        if len(wide) == n + k and wide.isdigit() and wide[:1] != b"0" and int(wide) % 10 ** n == int(digits):
            whole = format(Decimal(int(wide)).scaleb(-it.scale), "f")
            sign = "-" if lead and python_from_field[:1] == b"-" else ""
            return (f"The Python value {sign}{whole} has {k} more digit{'s' if k > 1 else ''} than PIC {pic_text(it.pic)} holds, so its "
                    f"digits and every later field moved right. COBOL kept only the low-order digits, as it does without ON SIZE ERROR.")
    return None


def explain(record: Item | None, cobol: bytes, python: bytes, source: Path | None = None, relative: bool = False) -> dict | None:
    """Explain the first differing field of one output record, or None when there is no layout or no field differs."""
    if record is None or cobol is None or python is None:
        return None
    if relative:
        cobol, python = cobol[9:], python[9:]
    size = record.size
    e, a = cobol.ljust(size, b" "), python.ljust(size, b" ")
    for lf in leaves(record):
        eb, ab = e[lf.offset:lf.offset + lf.width], a[lf.offset:lf.offset + lf.width]
        if eb == ab:
            continue
        it = lf.item
        cls, reason = classify(it, eb, ab, rounded_lines(source) if it.scale > 0 else [])
        overflow = _overflow(it, eb, python[lf.offset:])
        if overflow:
            cls, reason = "Size error or overflow", overflow
        return {"field": lf.name, "record": it.record, "pic": pic_text(it.pic or ""), "usage": USAGE_NAMES.get(it.usage, it.usage.upper()),
                "offset": lf.offset + 1, "width": lf.width, "cobol": _side(eb, _number(it, eb)), "python": _side(ab, _number(it, ab)),
                "class": cls, "reason": reason}
    return None


def to_text(x: dict) -> str:
    """One line for reports and the MCP result."""
    return (f"{x['field']} (PIC {x['pic']} {x['usage']}, bytes {x['offset']}-{x['offset'] + x['width'] - 1} of {x['record']}): "
            f"COBOL {x['cobol']['value']} [{x['cobol']['hex']}], Python {x['python']['value']} [{x['python']['hex']}]. "
            f"{x['class']}: {x['reason']}")
