# Explain a difference in COBOL terms: tasks

Status is checked against the repository. `[x]` means a test covers it.

- [x] E1 Locate the first differing field through the record layout: name, record, PIC, USAGE, 1-based offset, width, bytes in hex
      and as text, both values decoded (`seance/explain.py`; `test_rounding_names_the_field_its_place_and_both_values`)
- [x] E1 No layout means no explanation (`test_nothing_to_explain`)
- [x] E2 Rounding with the ROUNDED lines of the source as evidence (`test_rounding_...`, `test_rounded_evidence_comes_from_the_source`)
- [x] E2 Sign, Spaces vs zeros, Packed-decimal decode, Truncation, Encoding (one probe each)
- [x] E2 Size error or overflow, from the payroll float port's measured bytes (`test_a_python_value_too_big_for_its_field_is_a_size_error`)
- [x] E2 Unclassified when no rule applies, including integers one apart (`test_no_evidence_means_unclassified`)
- [x] E3 JSON report and history (`Diff.to_dict`), Markdown report and the `verify_migration` MCP result (`test_the_report_carries_the_explanation`)
- [x] E3 Check tab (`explainHtml`; ui_check "a restless check explains the first differing field in COBOL terms")
- [x] E3 Repair Replay candidates (`test_repair_replay_explains_both_planted_bugs`)
- [x] E4 Payroll float port explained as Rounding against GnuCOBOL (`test_payroll_float_port_is_explained_as_rounding`)
- [x] E4 Loan float port: its crash stays a run difference, its records are explained (`test_loan_float_port_crash_is_a_run_difference_not_a_field`)
- [ ] The proof certificate (T1.2) would carry the explanation too. The certificate was cut in this pass for time.
