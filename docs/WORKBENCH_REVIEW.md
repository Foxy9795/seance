# Séance workbench review

The workbench is for reviewing migrations, not just generating Python. This deliberately prioritizes a few high-value jobs over more top-level menus.

| Friction found | Change |
| --- | --- |
| The mascot became a small, blurry shape in the header and the browser tab. | A simple conversion-and-check badge is shared by the wordmark and favicon. The mascot remains in onboarding. |
| The opening workspace put diagnostics ahead of the program list and did not help users resume. | Next step and recent tabs come first. Detailed stats and the migration steps can be expanded. Search covers more than program names. |
| Saved and typed input looked interchangeable, even when the typed view was ignored. | Try Input explicitly separates replay and manual input, keeps the scratch draft in memory, and saves named cases using fresh COBOL output. |
| Test sets were hard to find, and a batch upload could lose its destination or encoding on the second file. | Search, origin filters, sorting, and a fixed upload destination and encoding for the entire batch. |
| Sharing review status meant showing source or assembling screenshots. | Export Handoff downloads status, evidence counts, and next actions without copying raw code, inputs, or diagnostics. |
| Much of the UI used low-emphasis gray on purple surfaces and small typography. | Slate surfaces, warm amber controls, semantic mint and coral, stronger borders, and larger defaults. Existing font-size choices remain valid. |

## What still needs work

- Larger projects need explicit milestones and review ownership, not merely a sorted list of programs.
- It is still hard to tell what changed between two historical checks side by side. The individual checks already exist, but a paired view remains to be built.
- Packed and binary records still need a saved set or file upload; the scratchpad cannot edit them field by field.
- Compatibility is based on tested COBOL features, not a claim that every source can be migrated. A full accessibility audit with assistive technology was not performed.
