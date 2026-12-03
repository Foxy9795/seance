"""Representative data contracts, including refusals rather than lossy output."""
import json
import math
import tomllib

import pytest

from seance.format_lab import FormatLabError, convert


DATA = {
    "database": {"host": "localhost", "ports": [5432, 5433], "active": True},
    "prose": ["yes", "1e3", "null", "012", "🚀", "line 1\nline 2", "\u007f", ""],
    "threshold": 0.1, "large": 9007199254740991, "signed": -0.0, "empty": {},
}


@pytest.mark.parametrize("target", ["json", "yaml", "toml"])
def test_json_contract_roundtrips_through_each_writer(target):
    report = convert("json", target, json.dumps(DATA))
    assert report["verified"] is True
    assert len(report["checks"]) == 3 and all(row["passed"] for row in report["checks"])
    back = json.loads(convert(target, "json", report["artifact"])["artifact"])
    assert back == DATA
    assert type(back["database"]["active"]) is bool
    assert math.copysign(1, back["signed"]) < 0
    if target == "toml":
        assert tomllib.loads(report["artifact"]) == DATA


def test_yaml_source_preserves_boolean_and_conventional_decimal_semantics():
    text = "on: yes\nvalid: true\namount: .25\nrate: 1e-3\nhex: 0xA0\nvalue: null\n"
    assert json.loads(convert("yaml", "json", text)["artifact"]) == {
        "on": "yes", "valid": True, "amount": 0.25, "rate": 0.001, "hex": 160, "value": None,
    }


@pytest.mark.parametrize(("source", "target", "text", "message"), [
    ("json", "yaml", '{"a": 1,"a": 2}', "Duplicate"),
    ("json", "yaml", '{"a": null,"\\u0061": 2}', "Duplicate"),
    ("yaml", "json", "x: [{a: 1, a: 2}]", "Duplicate"),
    ("yaml", "json", "a: &first 1\nb: *first", "anchors"),
    ("yaml", "json", "a: !custom 1", "tags"),
    ("yaml", "json", "a: <<\n<<: {a: b}", "merge"),
    ("yaml", "json", "a: 2024-03-03", "date or timestamp"),
    ("yaml", "json", "42: is not a string key", "mapping keys"),
    ("yaml", "json", "---\na\n---\nb", "one YAML document"),
    ("yaml", "json", "%YAML 1.1\n---\na: yes", "YAML 1.2"),
    ("toml", "json", "a=1\na=2", "duplicate"),
    ("toml", "json", "started=1979-05-27T07:32:00Z", "date or timestamp"),
    ("json", "yaml", "NaN", "Non-finite"),
    ("yaml", "json", "n: .inf", "Non-finite"),
    ("toml", "json", "n = +inf", "Non-finite"),
    ("json", "yaml", "9007199254740992", "portable JSON integer range"),
    ("json", "yaml", "0.123456789012345678901", "lose precision"),
    ("json", "yaml", "1e-999", "lose precision"),
    ("json", "toml", "[]", "root"),
    ("json", "toml", '{"nested":[{"missing":null}]}', "no null"),
    ("json", "yaml", '"\\ud800"', "Unicode"),
    ("json", "yaml", "["*50 + "0" + "]"*50, "nesting"),
    ("yaml", "json", "["*50 + "0" + "]"*50, "nesting"),
    ("json", "yaml", "[" + ",".join(["0"]*30001) + "]", "too many values"),
    ("json", "yaml", '"' + "a"*800_001 + '"', "800 KB limit"),
], ids=lambda value: value if isinstance(value, str) and len(value) < 40 else "input")
def test_format_lab_refuses_unsupported_or_unsafe_contracts(source, target, text, message):
    with pytest.raises(FormatLabError, match=message):
        convert(source, target, text)
