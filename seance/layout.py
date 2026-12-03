"""Byte-accurate COBOL data layout: every 01 record is a block of bytes, every item a typed view into it.

Sizes and encodings follow GnuCOBOL's defaults, measured with probe programs:
  DISPLAY numeric   one byte per digit, sign overpunched in the last digit unless SIGN ... SEPARATE
  COMP-3            packed decimal, digits//2 + 1 bytes, sign nibble C (+), D (-), F (unsigned)
  COMP, BINARY,     big-endian two's complement; 1, 2, 4 or 8 bytes for 1-2, 3-4, 5-9, 10-18 digits
  COMP-4
  COMP-5            the same sizes, little-endian (native)
  INDEX             4 bytes
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from .cobol_num import edited_supported
from .editing import EditError, alpha_edited_ok, blank_decimal_tail, parse_numeric

_PIC_REPEAT = re.compile(r"([9XSVAPZB0*$+\-,./CRDN])\((\d+)\)")
_ITEM = re.compile(r"^(\d{1,2})\s+([A-Z0-9][A-Z0-9-]*)(?:\s+(.*))?$", re.S | re.I)


class LayoutError(ValueError):
    pass


def expand_pic(pic: str) -> str:
    return _PIC_REPEAT.sub(lambda m: m.group(1) * int(m.group(2)), pic.upper())


def binary_size(digits: int) -> int:
    return 1 if digits <= 2 else 2 if digits <= 4 else 4 if digits <= 9 else 8


@dataclass
class Item:
    name: str
    level: int
    record: str = ""
    parent: "Item | None" = field(default=None, repr=False)
    children: list["Item"] = field(default_factory=list, repr=False)
    offset: int = 0  # bytes from the start of the 01 record, first occurrence
    size: int = 0  # bytes of one occurrence
    occurs: int = 0  # 0 when not a table
    depending: str | None = None
    keys: list = field(default_factory=list)  # OCCURS ... ASCENDING / DESCENDING KEY IS a b: [(direction, name), ...] in the order written
    usage: str = "display"  # display, packed, binary, native, index
    kind: str = "group"  # group, alpha, num, edited
    digits: int = 0
    scale: int = 0
    signed: bool = False
    sign: str = "none"  # none, trailing_over, leading_over, trailing_sep, leading_sep
    pic: str = ""
    justified: bool = False
    blank_zero: bool = False
    value: object = None  # initial value (literal or figurative name)
    value_all: bool = False
    redefines: str | None = None
    conds: list[tuple[str, list]] = field(default_factory=list)
    indexes: list[str] = field(default_factory=list)
    cond_false: dict = field(default_factory=dict)  # condition name -> the value SET ... TO FALSE moves (88 ... FALSE IS)
    sign_clause: str = ""  # its own SIGN clause (leading_sep, trailing_over, ...), which items under a group inherit
    usage_words: str = ""  # its own USAGE clause as written (COMP-3, BINARY, ...), which items under a group inherit
    renames: list["Item"] = field(default_factory=list, repr=False)  # on an 01: its level 66 RENAMES items

    def dims(self) -> list[tuple[int, int]]:
        """(count, stride) for each OCCURS on this item and its ancestors, outermost first."""
        out, node = [], self
        while node is not None:
            if node.occurs:
                out.append((node.occurs, node.size))
            node = node.parent
        return list(reversed(out))

    @property
    def max_value(self) -> Decimal:
        return Decimal(10**self.digits - 1).scaleb(-self.scale)

    def spec(self) -> list:
        """Compact form for the runtime (see seance.runtime.Program)."""
        return [self.record, self.offset, self.size, self.kind, self.usage, self.digits, self.scale, self.signed, self.sign,
                self.pic, self.dims(), [c.name for c in self.children], self.justified, self.blank_zero]


def _separators(text: str) -> str:
    """A comma or semicolon followed by a space is a separator, the same as a space (outside literals)."""
    out, quote = [], ""
    for i, ch in enumerate(text):
        if quote:
            quote = "" if ch == quote else quote
        elif ch in "\"'":
            quote = ch
        elif ch in ",;" and i + 1 < len(text) and text[i + 1] in " \t":
            ch = " "  # (a comma that ends the entry, just before its period, belongs to the picture: PIC 9,9,)
        out.append(ch)
    return "".join(out)


def _tokens(text: str) -> list[str]:
    return re.findall(r"\"(?:[^\"]|\"\")*\"|'(?:[^']|'')*'|[^\s]+", text)


def parse_literal(tok: str):
    t = tok.strip()
    u = t.upper()
    if u in ("SPACE", "SPACES", "ZERO", "ZEROS", "ZEROES", "HIGH-VALUE", "HIGH-VALUES", "LOW-VALUE", "LOW-VALUES", "QUOTE", "QUOTES", "NULL", "NULLS"):
        return {"SPACES": "SPACE", "ZEROS": "ZERO", "ZEROES": "ZERO", "HIGH-VALUES": "HIGH", "HIGH-VALUE": "HIGH",
                "LOW-VALUES": "LOW", "LOW-VALUE": "LOW", "QUOTES": "QUOTE", "NULL": "LOW", "NULLS": "LOW"}.get(u, u)
    if len(t) >= 2 and t[0] in "\"'" and t[-1] == t[0]:
        return t[1:-1].replace(t[0] * 2, t[0])
    if len(t) >= 3 and t[0] in "xX" and t[1] in "\"'":
        return bytes.fromhex(t[2:-1]).decode("latin-1")
    try:
        return Decimal(t)
    except Exception:
        return None


_USAGE = re.compile(r"\b(COMP(?:UTATIONAL)?(?:-[0-9X])?|BINARY(?:-(?:CHAR|SHORT|LONG|DOUBLE|INT))?|PACKED-DECIMAL|"
                    r"FLOAT-(?:SHORT|LONG)|(?:SIGNED|UNSIGNED)-(?:CHAR|SHORT|LONG|DOUBLE|INT)|POINTER|"
                    r"(?<![A-Z-])INDEX(?![A-Z-])|(?<=USAGE )DISPLAY|(?<=USAGE IS )DISPLAY)\b")
_SIGN = re.compile(r"(?:\bSIGN\s+(?:IS\s+)?)?\b(LEADING|TRAILING)\b(\s+SEPARATE(?:\s+CHARACTER)?)?", re.I)


def _sign_clause(text: str) -> str:
    """leading_sep, leading_over, trailing_sep or trailing_over from a SIGN clause, or ""; literals are not looked at."""
    sm = _SIGN.search(re.sub(r"\"(?:[^\"]|\"\")*\"|'(?:[^']|'')*'", " ", text))
    return f"{sm.group(1).lower()}_{'sep' if sm.group(2) else 'over'}" if sm else ""


def _numeric_from_pic(item: Item, p: str, tail: str, inherited: str = "") -> None:
    lead = re.fullmatch(r"(S?)V?(P+)(9+)", p)  # PPP99: the digits sit below the decimal point, after P zeros
    trail = re.fullmatch(r"(S?)(9+)(P+)V?", p)  # 999PP: the digits sit above P zeros
    m = re.fullmatch(r"(S?)(9*)(?:V(9*))?", p)
    if lead:
        item.signed = bool(lead.group(1))
        item.kind, item.digits, item.scale = "num", len(lead.group(3)), len(lead.group(2)) + len(lead.group(3))
    elif trail:
        item.signed = bool(trail.group(1))
        item.kind, item.digits, item.scale = "num", len(trail.group(2)), -len(trail.group(3))
    elif m:
        item.signed = bool(m.group(1))
        ints, decs = len(m.group(2)), len(m.group(3) or "")
        item.kind, item.digits, item.scale = "num", ints + decs, decs
    else:
        raise LayoutError(f"{item.name}: the picture {p} is not supported yet.")
    if item.signed and item.usage == "display":
        item.sign = _sign_clause(tail) or inherited or "trailing_over"
    if item.usage == "display":
        item.size = item.digits + (1 if item.sign.endswith("_sep") else 0)
        if item.blank_zero and not item.signed:
            if "P" in p:
                raise LayoutError(f"{item.name}: BLANK WHEN ZERO with P scaling is not supported.")
            # GnuCOBOL 3.1.2 assigns numeric-edited semantics to these
            # unsigned fields, and adds a storage byte when V has digits after it.
            item.kind = "edited"
            item.size += bool(blank_decimal_tail(p))
    elif item.usage == "packed":
        item.size = item.digits // 2 + 1
    elif item.usage in ("binary", "native"):
        item.size = binary_size(item.digits)


def parse_entries(entries: list[tuple[int, str]]) -> list[Item]:
    """Level-numbered data descriptions -> 01 Items with children, offsets and sizes."""
    roots: list[Item] = []
    stack: list[Item] = []
    needs_pic: list[tuple[Item, int]] = []
    pending_renames: list[tuple] = []
    last: Item | None = None
    fillers = 0
    for line, text in entries:
        text = _separators(re.sub(r"\.\s*$", "", text.strip()))
        m = _ITEM.match(text)
        if not m:
            raise LayoutError(f"line {line}: cannot read this data description: {text[:70]!r}")
        level, name, rest = int(m.group(1)), m.group(2).upper(), (m.group(3) or "").strip()
        if level == 88:
            if last is None:
                continue
            vm = re.search(r"\bVALUES?\s+(?:IS\s+|ARE\s+)?(.*)$", rest, re.I | re.S)
            toks = _tokens(vm.group(1)) if vm else []
            choices, i = [], 0
            fm = re.search(r"\bFALSE\s+(?:IS\s+)?(\"(?:[^\"]|\"\")*\"|'(?:[^']|'')*'|[^\s]+)", rest, re.I)
            if fm:
                last.cond_false[name] = parse_literal(fm.group(1))
            while i < len(toks):
                if toks[i].upper() in ("FALSE",) or toks[i].upper() == "WHEN":
                    break
                lo = parse_literal(toks[i])
                hi = None
                if i + 2 < len(toks) and toks[i + 1].upper() in ("THRU", "THROUGH"):
                    hi = parse_literal(toks[i + 2])
                    i += 2
                if lo is not None:
                    choices.append((lo, hi))
                i += 1
            last.conds.append((name, choices))
            continue
        if level == 66:
            rn = re.match(r"RENAMES\s+([A-Z0-9-]+(?:\s+(?:OF|IN)\s+[A-Z0-9-]+)*)(?:\s+(?:THRU|THROUGH)\s+([A-Z0-9-]+(?:\s+(?:OF|IN)\s+[A-Z0-9-]+)*))?$",
                          rest.upper())
            if not rn or not roots:
                raise LayoutError(f"line {line}: cannot read this RENAMES entry: {text[:70]!r}")
            pending_renames.append((line, name, rn.group(1), rn.group(2), roots[-1]))
            continue
        if level == 78:
            raise LayoutError(f"line {line}: level 78 constants are not supported yet.")
        if level == 77:
            level = 1
        if name == "FILLER":
            fillers += 1
            name = f"FILLER#{line}-{fillers}"
        it = Item(name, level)
        upper = rest.upper()
        it.sign_clause = _sign_clause(re.sub(r"\bPIC(?:TURE)?\s+(?:IS\s+)?\S+", " ", rest, flags=re.I))
        inherited = next((s.sign_clause for s in reversed(stack) if s.level < level and s.sign_clause), "")
        bare = re.sub(r"\"(?:[^\"]|\"\")*\"|'(?:[^']|'')*'", " ", upper)  # literals are not clauses
        own = [m.group(1) for m in _USAGE.finditer(re.sub(r"\bINDEXED\s+BY\b.*", " ", bare))]
        it.usage_words = " ".join(own)
        if not own:  # USAGE on a group applies to every item under it that says none of its own
            inherited_usage = next((s.usage_words for s in reversed(stack) if s.level < level and s.usage_words), "")
            if inherited_usage:
                upper = upper + " " + inherited_usage
        rm = re.search(r"\bREDEFINES\s+([A-Z0-9-]+)", upper)
        it.redefines = rm.group(1) if rm else None
        om = re.search(r"\bOCCURS\s+(\d+)(?:\s+TO\s+(\d+))?(?:\s+TIMES)?", upper)
        if om:
            it.occurs = int(om.group(2) or om.group(1))
            dm = re.search(r"\bDEPENDING\s+ON\s+([A-Z0-9-]+)", upper)
            it.depending = dm.group(1) if dm else None
            stops = {"ASCENDING", "DESCENDING", "INDEXED", "VALUE", "PIC", "PICTURE", "USAGE", "COMP", "COMP-3", "COMP-5", "BINARY", "SYNC",
                     "SYNCHRONIZED", "JUST", "JUSTIFIED", "DEPENDING", "TIMES", "BY"}
            for km in re.finditer(r"\b(ASCENDING|DESCENDING)\s+(?:KEY\s+)?(?:IS\s+)?([A-Z0-9-]+(?:[\s,]+[A-Z0-9-]+)*)", upper):
                for w in re.split(r"[\s,]+", km.group(2)):
                    if w in stops:
                        break
                    it.keys.append((km.group(1), w))
            im = re.search(r"\bINDEXED\s+(?:BY\s+)?([A-Z0-9-]+(?:\s*,?\s*[A-Z0-9-]+)*)", upper)
            if im:
                stop = {"ASCENDING", "DESCENDING", "KEY", "VALUE", "PIC", "PICTURE", "USAGE", "COMP", "COMP-3"}
                for w in re.split(r"[\s,]+", im.group(1)):
                    if w in stop:
                        break
                    it.indexes.append(w)
        if re.search(r"\bCOMP(?:UTATIONAL)?-3\b|\bPACKED-DECIMAL\b", upper):
            it.usage = "packed"
        elif re.search(r"\bCOMP(?:UTATIONAL)?-5\b", upper):
            it.usage = "native"
        elif re.search(r"\bCOMP(?:UTATIONAL)?-1\b|\bFLOAT-SHORT\b", upper):
            it.usage, it.kind, it.size, it.digits, it.scale, it.signed = "float", "num", 4, 16, 4, True
        elif re.search(r"\bCOMP(?:UTATIONAL)?-2\b|\bFLOAT-LONG\b", upper):
            it.usage, it.kind, it.size, it.digits, it.scale, it.signed = "double", "num", 8, 18, 6, True
        elif re.search(r"\bUSAGE\s+(?:IS\s+)?INDEX\b|(?<![A-Z-])INDEX(?![A-Z-])", upper) and "INDEXED" not in upper:
            it.usage, it.kind, it.size, it.digits = "index", "num", 4, 9
        elif re.search(r"\bPOINTER\b", upper):
            raise LayoutError(f"{name}: POINTER items are not supported.")
        elif re.search(r"\b(?:COMP(?:UTATIONAL)?(?:-4)?|BINARY)\b", upper):
            it.usage = "binary"
        bm = re.search(r"\b(?:BINARY|SIGNED|UNSIGNED)-(CHAR|SHORT|LONG|DOUBLE|INT)\b", upper)
        it.justified = bool(re.search(r"\bJUST(?:IFIED)?(?:\s+RIGHT)?\b", upper))
        it.blank_zero = bool(re.search(r"\bBLANK\s+(?:WHEN\s+)?ZERO(?:S|ES)?\b", upper))
        vm = re.search(r"\bVALUES?\s+(?:IS\s+)?(ALL\s+)?(\"(?:[^\"]|\"\")*\"|'(?:[^']|'')*'|[xX]['\"][0-9A-Fa-f]*['\"]|[^\s]+)", rest, re.I)
        if vm:
            it.value = parse_literal(vm.group(2))
            it.value_all = bool(vm.group(1))
        pm = re.search(r"\bPIC(?:TURE)?\s+(?:IS\s+)?(\S+)", rest, re.I)
        if pm and it.usage != "index":
            p = expand_pic(pm.group(1).rstrip(".").rstrip(";"))
            tail = rest[:pm.start()] + " " + rest[pm.end():]  # SIGN may be written before the PIC too
            if re.fullmatch(r"[XA9]+", p) and re.search(r"[XA]", p):
                it.kind, it.size, it.pic = "alpha", len(p), p
            elif alpha_edited_ok(p):  # alphanumeric-edited (XXBXX/XX): text with B, 0 and / inserted on a MOVE
                it.kind, it.size, it.pic = "alpha", len(p), p
            elif re.fullmatch(r"N+", p):
                raise LayoutError(f"{name}: national (PIC N) fields are not supported yet.")
            elif re.fullmatch(r"S?[9PV]+", p) and "9" in p and p.count("V") <= 1:
                it.pic = p
                _numeric_from_pic(it, p, tail, inherited)
            elif edited_supported(p):
                if it.usage != "display":
                    raise LayoutError(f"{name}: an edited picture must be USAGE DISPLAY.")
                it.kind, it.size, it.pic = "edited", parse_numeric(p).size, p
            else:
                why = ""
                try:
                    parse_numeric(p)
                except EditError as exc:
                    why = f": {exc}"
                raise LayoutError(f"{name}: the picture {pm.group(1)} is not supported yet{why}.")
            if it.kind == "num" and it.usage == "display" and it.digits > 38:
                raise LayoutError(f"{name}: more than 38 digits.")
        elif it.usage in ("float", "double"):
            pass  # floating point has no PIC
        elif bm and not pm:  # BINARY-CHAR/SHORT/LONG/DOUBLE: a COMP-5 of fixed size, signed unless said otherwise
            digits = {"CHAR": 2, "SHORT": 4, "LONG": 9, "INT": 9, "DOUBLE": 18}[bm.group(1)]
            it.usage, it.kind, it.digits, it.scale = "native", "num", digits, 0
            it.signed = not re.search(r"\bUNSIGNED(?:-[A-Z]+)?\b", upper)
            it.size, it.pic = binary_size(digits), ("S" if it.signed else "") + "9" * digits
        elif it.usage in ("packed", "binary", "native") and not pm:
            needs_pic.append((it, line))  # unless it turns out to be a group with items under it

        while stack and stack[-1].level >= level:
            stack.pop()
        if level == 1 or not stack:
            if level != 1 and not stack:
                raise LayoutError(f"line {line}: {name} appears before a 01 level record.")
            roots.append(it)
            it.record = it.name
        else:
            it.parent = stack[-1]
            it.parent.children.append(it)
            it.record = stack[0].record
        stack.append(it)
        last = it
    for it, line in needs_pic:
        if not it.children:
            raise LayoutError(f"{it.name}: a {it.usage} item needs a PIC clause.")
    for r in roots:
        _place(r, 0)
        _check_odo(r)
    for line, name, first, last_name, root in pending_renames:
        root.renames.append(_renames(line, name, first, last_name, root))
    return roots


def _renames(line: int, name: str, first: str, last_name: str | None, root: Item) -> Item:
    def find(ref: str) -> Item:
        parts = re.split(r"\s+(?:OF|IN)\s+", ref)
        found = [it for it in walk(root) if it.name == parts[0] and all(q in _ancestor_names(it) for q in parts[1:])]
        if len(found) != 1:
            raise LayoutError(f"line {line}: RENAMES {ref}: {'no' if not found else 'more than one'} such item in {root.name}.")
        if found[0].occurs or any(a.occurs for a in _ancestors(found[0])):
            raise LayoutError(f"line {line}: RENAMES {ref}: an item in a table cannot be renamed.")
        return found[0]

    a = find(first)
    it = Item(name, 66, record=root.record, offset=a.offset)
    if last_name is None:
        for attr in ("kind", "usage", "digits", "scale", "signed", "sign", "pic", "size", "justified", "blank_zero"):
            setattr(it, attr, getattr(a, attr))
        if it.kind == "group":
            it.kind = "group"
        return it
    b = find(last_name)
    end = max(b.offset + b.size, a.offset + a.size)
    it.kind, it.size = "alpha", end - a.offset  # the bytes from the first item through the last, as text
    return it


def _ancestors(it: Item):
    node = it.parent
    while node is not None:
        yield node
        node = node.parent


def _ancestor_names(it: Item) -> set[str]:
    return {a.name for a in _ancestors(it)} | {it.record}


def _place(it: Item, offset: int) -> int:
    """Assign offsets and sizes; returns the size of one occurrence of `it`."""
    it.offset = offset
    if it.kind == "group" and it.children:
        pos = offset
        by_name = {}
        end = offset
        for c in it.children:
            if c.redefines:
                base = by_name.get(c.redefines)
                if base is None:
                    raise LayoutError(f"{c.name} REDEFINES {c.redefines}, which is not an earlier sibling.")
                size = _place(c, base.offset)
                end = max(end, base.offset + size * max(c.occurs, 1))
                by_name[c.name] = c  # a later entry may redefine this one again
                continue
            size = _place(c, pos)
            by_name[c.name] = c
            pos += size * max(c.occurs, 1)
            end = max(end, pos)
        it.size = end - offset
    elif it.kind == "group":
        it.kind = "alpha"  # a group with no children and no PIC: treat as text of size 0
        it.size = 0
    return it.size


def _check_odo(record: "Item") -> None:
    """What GnuCOBOL 3.1.2 refuses: an OCCURS DEPENDING ON inside another, and any entry after one that is not subordinate to it."""
    order = list(walk(record))
    for k, d in enumerate(order):
        if not d.depending:
            continue
        sub = list(walk(d))
        for inner in sub[1:]:
            if inner.depending:
                raise LayoutError(f"{inner.name} cannot have OCCURS DEPENDING ON inside {d.name}, which has one too.")
        after = [x for x in order[k + len(sub):] if not x.redefines]
        if after:
            raise LayoutError(f"{d.name} cannot have OCCURS DEPENDING ON because {after[0].name} follows it in the same record.")

def walk(it: Item):
    yield it
    for c in it.children:
        yield from walk(c)


@dataclass
class Leaf:
    """An elementary field at a fixed byte position, for generating and decoding records."""
    name: str
    item: Item
    offset: int
    width: int


def leaves(record: Item) -> list[Leaf]:
    """Elementary fields of a record in byte order, tables expanded, REDEFINES overlays skipped.

    Offsets stored on items are for the first occurrence; `delta` adds the shift of enclosing occurrences.
    A field inside a table is labelled with its subscripts, e.g. AMOUNT(3).
    """
    out: list[Leaf] = []

    def visit(it: Item, delta: int, subs: list[int]) -> None:
        if it.redefines:
            return
        for k in range(max(it.occurs, 1)):
            d = delta + k * it.size
            s = subs + ([k + 1] if it.occurs else [])
            if it.kind == "group" and it.children:
                for c in it.children:
                    visit(c, d, s)
            else:
                label = "FILLER" if it.name.startswith("FILLER#") else it.name
                if s:
                    label += "(" + ",".join(map(str, s)) + ")"
                out.append(Leaf(label, it, it.offset + d - record.offset, it.size))  # relative to the item asked about

    if record.children:
        for c in record.children:
            visit(c, 0, [])
    else:
        out.append(Leaf(record.name, record, 0, record.size))
    return out
