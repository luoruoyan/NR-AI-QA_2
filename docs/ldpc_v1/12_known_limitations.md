# Known limitations

- Coverage represents the profile-derived LDPC domain, not all legal 5G NR LDPC configurations. A/R, SNR and decoder-iteration interaction matrices are not complete.
- Full LDPC parity/syndrome requires an independently licensed reference. The present oracle checks systematic bits and geometry.
- The eight requested controlled fault models were each exercised once with a clean control. False-alarm probability and wider fault detection performance are not established. Scrambling-sequence conformance has no independent full Gold-sequence oracle.
- BG-R067 is a component discrepancy. The full scheduled-path impact remains unknown.
- The short-block standalone RV1 result is inconclusive, and the corresponding RV2 target has no final-source qualified case. Neither is an established product defect.
- The AWGN smoke has only eight TBs. BER/BLER estimates and Wilson interval are measurements, not performance acceptance.
- No Live model call was made. No API credential was present in this process.
- The LDPC runner checkpoints completed batches but does not yet support automatic resume or orphan reconciliation. The change-impact and pending regression handoff are initial implementations, not complete approved-bank integration.
- The combined coverage uses an independent merge of two same-source runs. The merge requires the original server evidence and does not turn public replay into a fresh GPU run.
- A complete 66-test GPU pytest run predates the final LDPC changes. The final source ran all 18 PUSCH tests and 21 selected LDPC tests.
- Some generated interaction obligations use one project requirement ID as a grouping reference. They do not yet carry the complete set of related requirement IDs for each BG/RV/CB/Qm interaction. A full many-to-many mapping needs review before using the interaction counts as requirement-level conformance claims.
- The generator derives interaction denominators from accepted complete profiles. It does not enumerate every theoretical cross-product or provide an exclusion reason for every unrealizable tuple in a broader LDPC domain.
