# Explain a difference in COBOL terms: requirements

A "Spirit restless" verdict says the bytes differ. A migration team and its auditor also need to know which COBOL field
differs, what both sides hold in it, and, when the evidence allows, why. This feature explains the first differing field.

## E1. Locate the field
As a developer reading a failed check, I see the COBOL field that differs, not only two lines of text.
- WHEN a saved or random run differs in an output record that has a record layout THEN the system SHALL name the first
  differing field with its level-01 record, PIC, USAGE, byte offset (1-based) and width.
- The system SHALL show the bytes the COBOL wrote and the bytes the Python wrote for that field, in hex and as text, and both
  values decoded by the field's PIC and USAGE.
- IF the output has no record layout (console lines, a print line without a layout) THEN the system SHALL explain nothing
  rather than guess.

## E2. Classify only on evidence
- WHEN both values are numbers and differ by exactly one unit in the last decimal place THEN the system SHALL classify the cause
  as **Rounding**, and SHALL say whether the COBOL source uses ROUNDED.
- WHEN both values have the same digits and differ only in sign THEN the system SHALL classify it as **Sign**.
- WHEN one side is all spaces and the other holds zero THEN the system SHALL classify it as **Spaces vs zeros**.
- WHEN the field is packed decimal (COMP-3) and one side's bytes are not valid packed decimal THEN the system SHALL classify it as
  **Packed-decimal decode**.
- WHEN the two numbers agree in their low-order digits and differ only in the high-order digits THEN the system SHALL classify it
  as **Truncation**.
- WHEN the two values are equal text but the bytes differ outside printable ASCII THEN the system SHALL classify it as **Encoding**.
- IF no rule applies THEN the system SHALL say **Unclassified** and still show the bytes. It SHALL NOT guess.

## E3. Everywhere a verdict is read
- The explanation SHALL appear in the Check tab, in the Markdown report (and so in the `verify_migration` MCP result that Kiro
  reads), and in the JSON report.
- The explanation SHALL NOT change the verdict. The compiled COBOL output stays the judge.

## E4. Tests
- The payroll float port (`samples/payroll/naive.py`) SHALL be explained as Rounding on its gross-pay field, with the two values
  re-measured from a real run.
- The loan float port, Repair Replay's two planted bugs and at least five constructed probes (one per class, and Unclassified)
  SHALL have tests.
