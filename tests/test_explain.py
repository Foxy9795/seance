"""A difference is explained in COBOL terms: the field, its PIC and USAGE, its bytes on both sides, and a cause only when the
bytes show one (.kiro/specs/explain-difference)."""
import json
from decimal import Decimal

import pytest

from seance.cases import spec_of
from seance.codec import encode
from seance.explain import CLASSES, explain, rounded_lines
from seance.layout import leaves, parse_entries
from seance.recorder import cobc_available
from seance.report import _diff_md

needs_cobol = pytest.mark.skipif(not cobc_available(), reason="GnuCOBOL not installed")


def rec(*fields):
    (r,) = parse_entries([(1, "01 REC.")] + [(i + 2, f"02 {f}.") for i, f in enumerate(fields)])
    return r


def enc(r, **values):
    buf = bytearray(b" " * r.size)
    for lf in leaves(r):
        if lf.name in values:
            v = values[lf.name]
            buf[lf.offset:lf.offset + lf.width] = v if isinstance(v, bytes) else encode(spec_of(lf.item), v)
    return bytes(buf)


def test_rounding_names_the_field_its_place_and_both_values():
    r = rec("EMP PIC X(4)", "GROSS PIC 9(5)V99")
    x = explain(r, enc(r, EMP=b"A001", GROSS=Decimal("40149.20")), enc(r, EMP=b"A001", GROSS=Decimal("40149.19")))
    assert (x["field"], x["pic"], x["usage"], x["offset"], x["width"]) == ("GROSS", "9(5)V99", "DISPLAY", 5, 7)
    assert (x["cobol"]["value"], x["python"]["value"], x["class"]) == ("40149.20", "40149.19", "Rounding")
    assert x["cobol"]["hex"] == "34 30 31 34 39 32 30" and "0.01" in x["reason"]


def test_a_python_value_too_big_for_its_field_is_a_size_error():
    """Measured on the payroll float port: COBOL 479835.20 in PIC 9(6)V99; the Python wrote 1479835.20, one byte too many."""
    r = rec("EMP PIC X(6)", "GROSS PIC 9(6)V99", "TAX PIC 9(6)V99")
    cobol = b"E00001" + b"47983520" + b"00999846"
    python = b"E00001" + b"147983520" + b"00999846"
    x = explain(r, cobol, python)
    assert (x["field"], x["pic"], x["class"]) == ("GROSS", "9(6)V99", "Size error or overflow")
    assert "1479835.20 has 1 more digit than PIC 9(6)V99" in x["reason"]
    # the same evidence when the record was cut to its length (line files are): the later field lost its last byte
    assert explain(r, cobol, python[:len(cobol)])["class"] == "Size error or overflow"


def test_sign():
    r = rec("AMT PIC S9(3)V99")
    assert explain(r, enc(r, AMT=Decimal("123.45")), enc(r, AMT=Decimal("-123.45")))["class"] == "Sign"


def test_spaces_vs_zeros():
    r = rec("QTY PIC 9(5)")
    x = explain(r, enc(r, QTY=b"     "), enc(r, QTY=Decimal(0)))
    assert x["class"] == "Spaces vs zeros" and "COBOL wrote spaces" in x["reason"]


def test_packed_decimal_decode():
    r = rec("BAL PIC S9(5) COMP-3")
    good = enc(r, BAL=Decimal(12345))
    assert good == b"\x12\x34\x5c"
    x = explain(r, good, b"\x12\x34\x5a")
    assert (x["usage"], x["class"]) == ("COMP-3", "Packed-decimal decode") and "Python bytes" in x["reason"]


def test_truncation_of_high_order_digits():
    r = rec("TOTAL PIC 9(5)")
    x = explain(r, enc(r, TOTAL=Decimal(234)), enc(r, TOTAL=Decimal(1234)))
    assert x["class"] == "Truncation" and "COBOL value keeps only the low-order digits" in x["reason"]


def test_encoding():
    r = rec("CITY PIC X(4)")
    assert explain(r, enc(r, CITY=b"CAF\xc9"), enc(r, CITY=b"CAF?"))["class"] == "Encoding"


@pytest.mark.parametrize(("cobol", "python"), [(Decimal(123), Decimal(456)), (Decimal(5), Decimal(4))])
def test_no_evidence_means_unclassified(cobol, python):
    """An integer one apart is not called rounding: a loop that counts one too many looks the same."""
    r = rec("N PIC 9(3)")
    assert explain(r, enc(r, N=cobol), enc(r, N=python))["class"] == "Unclassified"


def test_nothing_to_explain():
    r = rec("N PIC 9(3)")
    same = enc(r, N=Decimal(7))
    assert explain(r, same, same) is None and explain(None, b"1", b"2") is None


def test_rounded_evidence_comes_from_the_source(tmp_path):
    src = tmp_path / "p.cbl"
    src.write_text("       PROCEDURE DIVISION.\n      * ROUNDED in a comment does not count\n"
                   "           COMPUTE GROSS ROUNDED = HOURS * RATE.\n", encoding="latin-1")
    assert rounded_lines(src) == [3]
    r = rec("GROSS PIC 9(5)V99")
    (lf,) = leaves(r)
    x = explain(r, enc(r, GROSS=Decimal("1.10")), enc(r, GROSS=Decimal("1.09")), src)
    assert "ROUNDED at line 3" in x["reason"]


def test_the_report_carries_the_explanation():
    r = rec("GROSS PIC 9(5)V99")
    x = explain(r, enc(r, GROSS=Decimal("40149.20")), enc(r, GROSS=Decimal("40149.19")))
    lines = _diff_md({"stream": "OUTPUT.DAT", "index": 0, "expected": "a", "actual": "b", "fields": [], "explain": x})
    assert any(line.startswith("  - Explained: GROSS (PIC 9(5)V99 DISPLAY, bytes 1-7") and "Rounding" in line for line in lines)


def _explained(report):
    diffs = list(report.diffs) + list((report.random_failure or {}).get("diffs", []))
    return [d["explain"] for d in diffs if d.get("explain")]


@needs_cobol
def test_payroll_float_port_is_explained_as_rounding():
    from seance.verify import verify

    report = verify("payroll", "migrated.payroll_naive", 10)
    found = _explained(report)
    print("PAYROLL", json.dumps([(x["field"], x["cobol"]["value"], x["python"]["value"], x["class"]) for x in found]))
    assert not report.matched and found
    assert all(x["class"] in CLASSES for x in found)
    rounding = [x for x in found if x["class"] == "Rounding"]
    assert rounding and rounding[0]["field"] in {"OUT-GROSS", "OUT-TAX", "OUT-NET"}
    assert not [x for x in found if x["class"] == "Unclassified" and x["field"] == "OUT-GROSS" and x["python"]["value"].startswith("14798")]
    assert abs(Decimal(rounding[0]["cobol"]["value"]) - Decimal(rounding[0]["python"]["value"])) == Decimal("0.01")


@needs_cobol
def test_loan_float_port_crash_is_a_run_difference_not_a_field():
    from seance.verify import verify

    report = verify("loan", "migrated.loan_naive", 5)
    print("LOAN", json.dumps([(x["field"], x["cobol"]["value"], x["python"]["value"], x["class"]) for x in _explained(report)]), [d["stream"] for d in report.diffs[:5]])
    assert not report.matched
    assert all(d.get("explain") is None for d in report.diffs if d["stream"] == "run")
    assert all(x["class"] in CLASSES for x in _explained(report))


@needs_cobol
def test_repair_replay_explains_both_planted_bugs():
    from seance.repair_replay import replay

    rounding_bug = replay(False, True, None)
    status_bug = replay(True, False, None)
    print("REPLAY rounding", json.dumps([r["candidate"].get("explain") for r in rounding_bug["rows"]]))
    print("REPLAY status", json.dumps([r["candidate"].get("explain") for r in status_bug["rows"]]))
    wrong = [r["candidate"]["explain"] for r in rounding_bug["rows"] if not r["candidate"]["matched"]]
    assert wrong and all(x and x["class"] == "Rounding" for x in wrong)
    wrong = [r["candidate"]["explain"] for r in status_bug["rows"] if not r["candidate"]["matched"]]
    assert wrong and all(x and x["class"] in CLASSES for x in wrong)
    assert all(r["candidate"]["explain"] is None for r in replay(True, True, None)["rows"])
