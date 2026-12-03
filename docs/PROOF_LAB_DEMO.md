# Show Séance in one minute

Open Proof Lab and choose **Try Repair Replay**. The exercise uses a fictional loan program; the reference is live COBOL, not a screenshot or a stored verdict. No API key is needed.

| When | Show | Say |
| --- | --- | --- |
| 0–12 seconds | Run 3 known cases with both repairs off. | A port can look right and still calculate the wrong payment or report the wrong status. Here the original program is the answer key. |
| 12–30 seconds | Turn on rounding. Run again. Then turn on the legacy error status and rerun. | One fix takes us from 1/3 to 2/3. The other fixes the zero-term case. The ordinary loan still passes. |
| 30–48 seconds | Pick a seed and run 16 fresh cases. | A second set tests whether the repair held up on different input. The seed lets you repeat the same run. |
| 48–60 seconds | Download replay evidence. | The receipt has the inputs, outputs, selected repairs, and fingerprints of the code. It establishes what matched on these cases, not a guarantee about every future input. |

The bugs are deliberately planted in a bundled teaching example. Opening the separate COBOL workspace shows the same verify-first approach for a real migration. Evidence Bench applies that idea to supported config and data formats. No real customer data, paid service, or live deployment is needed for the demo.
