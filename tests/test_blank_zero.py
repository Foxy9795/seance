from decimal import Decimal

import pytest

from seance.cases import spec_of
from seance.codec import encode
from seance.editing import deedit_numeric
from seance.layout import LayoutError, parse_entries


def test_blank_zero_decimal_allocates_extra_byte_before_following_field():
    [record] = parse_entries([(1, "01 REC."), (2, "02 AMOUNT PIC 9(3)V99 BLANK WHEN ZERO."),
                              (3, "02 SUFFIX PIC X.")])
    amount, suffix = record.children
    assert (amount.kind, amount.size, suffix.offset, record.size) == ("edited", 6, 6, 7)
    assert encode(spec_of(amount), Decimal("12.34")) == b"012340"
    assert encode(spec_of(amount), Decimal(0)) == b" " * 6
    assert deedit_numeric("012340", amount.pic, blank_zero=True) == Decimal("123.4")


def test_scaled_blank_zero_is_refused_instead_of_guessing_field_layout():
    with pytest.raises(LayoutError, match="BLANK WHEN ZERO with P scaling"):
        parse_entries([(1, "01 AMOUNT PIC VPP99 BLANK WHEN ZERO.")])
