# Explain a difference in COBOL terms: design

## Where it runs
`seance/explain.py` holds one function, `explain(record, cobol_bytes, python_bytes, source)`. `cases.compare` calls it for every
differing record of a file that has a record layout, next to the existing field-by-field decode, and stores the result on the
`Diff` (`explain`, serialised only when present). Everything that already carries diffs carries it with no further wiring:
- the JSON report and the check history (diff dicts),
- the Markdown report (`report._diff_md` adds an "Explained:" line), which is also what the `verify_migration` MCP tool returns,
  so Kiro reads the same explanation a person sees,
- the Check tab (`diffBlock` in `web/index.html` renders `explainHtml` under each explained difference),
- Repair Replay (`lab_challenge.run` explains each candidate record that differs).

## Finding the field
`layout.leaves(record)` gives every elementary field in byte order with its offset and width (tables expanded, REDEFINES
overlays skipped). The first leaf whose bytes differ is the one explained. Relative files drop their 9-byte slot prefix first,
as `decode_fields` does.

## Classifier (first matching rule wins)
| Class | Evidence required |
| --- | --- |
| Packed-decimal decode | COMP-3 field and one side has a non-digit nibble or a last nibble that is not C, D or F |
| Spaces vs zeros | one side all spaces, the other all `0` or a value of zero |
| Sign | both numbers decode, same absolute value, different sign |
| Rounding | both numbers decode, the field has decimal places, and they differ by exactly one unit in the last place. The reason lists the source lines that use ROUNDED, or says there are none |
| Truncation | both numbers decode, same sign, the smaller is not zero and equals the larger with its high-order digits cut |
| Size error or overflow | an unsigned (or sign-leading-separate) DISPLAY field where the Python's digits, read 1 to 3 bytes wider, start with a non-zero digit and end in exactly the digits the COBOL kept |
| Encoding | alphanumeric field, same length, and every differing byte is outside plain ASCII on at least one side |
| Unclassified | none of the above |

Rejected alternatives:
- Calling any off-by-one integer "rounding". A loop that counts once too often looks the same, so integers need decimal places.
- Using a language model to guess the cause. The rule set stays deterministic: the same bytes always get the same answer.

## Correctness properties
- The verdict never depends on the explanation.
- `explain(r, x, x)` is `None`, and with no layout the result is `None`.
- Each class has a constructed probe in `tests/test_explain.py`, and the real float ports and Repair Replay's planted bugs run
  against GnuCOBOL in the same file.
