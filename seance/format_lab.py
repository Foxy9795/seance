"""Convert structured data only when the output reparses to the same values."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation
import json
import math
import re
import tomllib

import yaml

MAX_BYTES = 800_000
MAX_DEPTH = 40
MAX_NODES = 30_000
MAX_INTEGER = 2**53 - 1
_FORMATS = {"json", "yaml", "toml"}
_CORE = "tag:yaml.org,2002:"


class FormatLabError(ValueError):
    """Readable refusal rather than an output that changes meaning."""


def _integer(text: str) -> int:
    if len(text) > 17:
        raise FormatLabError("An integer exceeds the portable JSON integer range (±9,007,199,254,740,991).")
    value = int(text, 10)
    if abs(value) > MAX_INTEGER:
        raise FormatLabError("An integer exceeds the portable JSON integer range (±9,007,199,254,740,991).")
    return value


def _float(text: str) -> float:
    number = text.replace("_", "")
    try:
        if len(number) > 160:
            raise InvalidOperation
        n = float(number)
        if not math.isfinite(n):
            raise FormatLabError("Non-finite numbers (Infinity and NaN) are not portable.")
        if Decimal(number) != Decimal(str(n)):
            raise FormatLabError("A decimal would lose precision; quote it as text to preserve it.")
    except (ValueError, OverflowError, InvalidOperation) as exc:
        if isinstance(exc, FormatLabError):
            raise
        raise FormatLabError("A decimal is not portable; quote it as text to preserve it.") from exc
    return n


def _constant(_: str) -> None:
    raise FormatLabError("Non-finite numbers (Infinity and NaN) are not portable.")


def _pairs(pairs):
    out = {}
    for name, value in pairs:
        if name in out:
            raise FormatLabError("Duplicate keys are not allowed.")
        out[name] = value
    return out


class _Loader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        if not isinstance(node, yaml.MappingNode):
            raise FormatLabError("Expected a YAML mapping.")
        out = {}
        for key_node, value_node in node.value:
            if key_node.tag == _CORE + "merge":
                raise FormatLabError("YAML merge keys are not allowed.")
            key = self.construct_object(key_node, deep=deep)
            if type(key) is not str:
                raise FormatLabError("All mapping keys must be strings. Quote this YAML key.")
            if key in out:
                raise FormatLabError("Duplicate keys are not allowed.")
            out[key] = self.construct_object(value_node, deep=deep)
        return out


# Keep timestamp/merge detection, but replace YAML 1.1's ambiguous booleans
# and base-60 numerics with explicit booleans and conventional decimal numbers.
_CHANGED_TAGS = {_CORE + tag for tag in ("bool", "int", "float")}
_Loader.yaml_implicit_resolvers = {
    start: [(tag, pattern) for tag, pattern in options if tag not in _CHANGED_TAGS]
    for start, options in yaml.SafeLoader.yaml_implicit_resolvers.items()
}
_Loader.add_implicit_resolver(_CORE + "bool", re.compile(r"^(?:true|false|True|False|TRUE|FALSE)$"), "tTfF")
_Loader.add_implicit_resolver(_CORE + "int", re.compile(r"^(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)$"), "-+0123456789")
_Loader.add_implicit_resolver(
    _CORE + "float",
    re.compile(r"^(?:[-+]?(?:[0-9]+(?:\.[0-9]*)?|\.[0-9]+)(?:[eE][-+]?[0-9]+)?|[-+]?\.inf|\.nan)$", re.I),
    "-+.0123456789",
)


def _yaml_int(loader, node):
    value = loader.construct_scalar(node)
    if re.fullmatch(r"0(?:o[0-7]+|x[0-9a-fA-F]+)", value):
        if len(value) > 20:
            raise FormatLabError("An integer exceeds the portable JSON integer range (±9,007,199,254,740,991).")
        return _integer(str(int(value, 0)))
    if not re.fullmatch(r"[-+]?[0-9]+", value):
        raise FormatLabError("This YAML integer has an invalid format.")
    return _integer(value)


def _yaml_float(loader, node):
    value = loader.construct_scalar(node)
    if value.lower().lstrip("+-") in {".nan", ".inf"}:
        return _constant(value)
    return _float(value)


_Loader.add_constructor(_CORE + "int", _yaml_int)
_Loader.add_constructor(_CORE + "float", _yaml_float)
_Loader.add_constructor(_CORE + "merge", lambda loader, node: loader.construct_scalar(node))
_YAML_TAGS = {_CORE + tag for tag in ("str", "int", "float", "bool", "null", "seq", "map")}


def _yaml(text: str):
    docs = depth = nodes = 0
    for event in yaml.parse(text, Loader=_Loader):
        if isinstance(event, yaml.events.AliasEvent) or getattr(event, "anchor", None) is not None:
            raise FormatLabError("YAML anchors and aliases are not allowed. Expand them before converting.")
        if getattr(event, "tag", None) not in _YAML_TAGS | {None}:
            raise FormatLabError("Custom and non-portable YAML tags are not allowed.")
        if isinstance(event, yaml.events.DocumentStartEvent):
            docs += 1
            if event.version not in (None, (1, 2)):
                raise FormatLabError("Use YAML 1.2 or omit the YAML version directive.")
            if docs > 1:
                raise FormatLabError("Convert one YAML document at a time.")
        if isinstance(event, (yaml.events.MappingStartEvent, yaml.events.SequenceStartEvent)):
            depth += 1
            if depth > MAX_DEPTH:
                raise FormatLabError("Input nesting is too deep.")
        if isinstance(event, (yaml.events.MappingEndEvent, yaml.events.SequenceEndEvent)):
            depth -= 1
        if isinstance(event, (yaml.events.ScalarEvent, yaml.events.MappingStartEvent, yaml.events.SequenceStartEvent)):
            nodes += 1
            if nodes > MAX_NODES:
                raise FormatLabError("Input contains too many values.")
    if docs != 1:
        raise FormatLabError("Enter one YAML document.")
    return yaml.load(text, Loader=_Loader)


def _read(kind: str, text: str):
    try:
        if kind == "json":
            return json.loads(text, object_pairs_hook=_pairs, parse_int=_integer, parse_float=_float,
                              parse_constant=_constant)
        if kind == "yaml":
            return _yaml(text)
        return tomllib.loads(text, parse_float=_float)
    except json.JSONDecodeError as exc:
        raise FormatLabError(f"Invalid JSON at line {exc.lineno}, column {exc.colno}: {exc.msg}.") from exc
    except yaml.YAMLError as exc:
        mark = getattr(exc, "problem_mark", None)
        where = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        raise FormatLabError("Invalid YAML" + where + ". Check indentation and quoting.") from exc
    except tomllib.TOMLDecodeError as exc:
        message = str(exc)
        if re.search(r"duplicate|overwrite|already exists|redefine|declare.*twice", message, re.I):
            raise FormatLabError("TOML has a duplicate key or conflicting table.") from exc
        where = re.search(r"\(at line \d+, column \d+\)|\(at end of document\)", message)
        raise FormatLabError("Invalid TOML" + (" " + where[0] if where else "") + ". Check table and value syntax.") from exc
    except RecursionError as exc:
        raise FormatLabError("Input nesting is too deep.") from exc
    except (ValueError, KeyError) as exc:
        if isinstance(exc, FormatLabError):
            raise
        raise FormatLabError("The input contains an invalid or non-portable value.") from exc


def _validate(root):
    stack = [(root, 1)]
    nodes = 0
    while stack:
        value, depth = stack.pop()
        nodes += 1
        if nodes > MAX_NODES:
            raise FormatLabError("Input contains too many values.")
        if depth > MAX_DEPTH:
            raise FormatLabError("Input nesting is too deep.")
        kind = type(value)
        if kind is dict:
            if not all(type(key) is str for key in value):
                raise FormatLabError("All mapping keys must be strings.")
            stack.extend((v, depth + 1) for v in value.values())
            stack.extend((k, depth + 1) for k in value)
        elif kind is list:
            stack.extend((v, depth + 1) for v in value)
        elif kind is str:
            try:
                value.encode("utf-8")
            except UnicodeError as exc:
                raise FormatLabError("An invalid Unicode character cannot be converted.") from exc
        elif kind is int:
            if abs(value) > MAX_INTEGER:
                raise FormatLabError("An integer exceeds the portable JSON integer range (±9,007,199,254,740,991).")
        elif kind is float:
            if not math.isfinite(value):
                _constant("")
        elif value is not None and kind is not bool:
            raise FormatLabError("This value type is not portable (such as a date or timestamp). Quote it as text.")
    return nodes


def _q(text: str) -> str:
    return json.dumps(text, ensure_ascii=False).replace(chr(127), r"\u007F")


def _toml_value(value) -> str:
    if value is None:
        raise FormatLabError("TOML has no null value; remove it or use a quoted placeholder.")
    if type(value) is str:
        return _q(value)
    if type(value) is dict:
        return "{" + ", ".join(_q(k) + " = " + _toml_value(v) for k, v in value.items()) + "}"
    if type(value) is list:
        return "[" + ", ".join(_toml_value(v) for v in value) + "]"
    return json.dumps(value, allow_nan=False)


class _Dumper(yaml.SafeDumper):
    # Quote strings that a YAML 1.2 reader or a legacy 1.1 reader might coerce.
    yaml_implicit_resolvers = {
        key: _Loader.yaml_implicit_resolvers.get(key, []) + yaml.SafeDumper.yaml_implicit_resolvers.get(key, [])
        for key in _Loader.yaml_implicit_resolvers.keys() | yaml.SafeDumper.yaml_implicit_resolvers.keys()
    }

    def ignore_aliases(self, data):
        return True


def _emit(kind: str, value) -> str:
    if kind == "json":
        return json.dumps(value, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    if kind == "yaml":
        return yaml.dump(value, Dumper=_Dumper, sort_keys=False, allow_unicode=True, default_flow_style=False)
    if type(value) is not dict:
        raise FormatLabError("TOML needs an object/table at its root, not a list or scalar.")
    return "".join(_q(k) + " = " + _toml_value(v) + "\n" for k, v in value.items())


def _same(a, b) -> bool:
    if type(a) is not type(b):
        return False
    if type(a) is dict:
        return a.keys() == b.keys() and all(_same(v, b[k]) for k, v in a.items())
    if type(a) is list:
        return len(a) == len(b) and all(_same(x, y) for x, y in zip(a, b))
    if type(a) is float and a == b == 0:
        return math.copysign(1, a) == math.copysign(1, b)
    return a == b


def _size(text: str) -> int:
    try:
        return len(text.encode("utf-8"))
    except UnicodeError as exc:
        raise FormatLabError("An invalid Unicode character cannot be converted.") from exc


def parse(kind: str, text: str):
    """Parse a portable value without requiring a conversion target."""
    if kind not in _FORMATS:
        raise FormatLabError("Choose JSON, YAML, or TOML.")
    if _size(text) > MAX_BYTES:
        raise FormatLabError(f"Input exceeds the {MAX_BYTES // 1000} KB limit.")
    value = _read(kind, text)
    _validate(value)
    return value


def convert(source: str, target: str, text: str) -> dict:
    """Return output and verification evidence, or refuse an unverified conversion."""
    if source not in _FORMATS or target not in _FORMATS:
        raise FormatLabError("Choose JSON, YAML, or TOML.")
    if _size(text) > MAX_BYTES:
        raise FormatLabError(f"Input exceeds the {MAX_BYTES // 1000} KB limit.")
    value = _read(source, text)
    nodes = _validate(value)
    artifact = _emit(target, value)
    if _size(artifact) > MAX_BYTES:
        raise FormatLabError(f"Converted output exceeds the {MAX_BYTES // 1000} KB limit.")
    output = _read(target, artifact)
    _validate(output)
    if not _same(value, output):
        raise FormatLabError("The output did not round-trip exactly; no conversion was returned.")
    return {"source": source, "target": target, "artifact": artifact, "verified": True, "values": nodes,
            "checks": [{"label": "Source parsed with portable types and unique keys", "passed": True},
                       {"label": "Converted output parsed successfully", "passed": True},
                       {"label": "Values and types are unchanged", "passed": True}]}
