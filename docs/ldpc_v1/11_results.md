# LDPC QA result — PARTIAL

## Scope and evidence

The base checkout already contained LDPC Golden, RV, segmentation, BG probes, independent CRC/geometry/rate-matching checks and two controlled faults. This increment adds bounded coverage and RV candidates, eight paired fault experiments, independent target verification, frozen input binding, mock/replay risk validation, GPU batching, evidence qualification and a read-only Dashboard view. No new external 3GPP requirement identifier was invented. `specs/ldpc_requirements.yaml` retains the project IDs and source clauses.

The final source manifest is `d827f8f633de447e264f822cd57aa3e4d7603380845c52a34f28bfe0d00edf82`. Runs `ldpc-final-20261129-r5` and `ldpc-final-20261129-r6` used that source, the pinned SDK and the approved core provenance policy. Both report `CORE_RUNTIME_QUALIFIED`. Their actual per-case evidence, source/plan/input hashes, probes and saved fault arrays were independently rechecked before the two same-source runs were combined in `reports/ldpc_v1/ldpc-final-20261129-verified-r2/`.

The model contains 52 valid candidates, including 16 generated RV variants and eight new fault cases. The configured generated set had zero validation rejections. It defines six rule obligations, twelve parameter obligations, 27 pair targets, 25 selected triple targets and ten fault targets. This is a bounded profile-derived domain.

| Coverage category | GPU exercised | Verified | Target |
| --- | ---: | ---: | ---: |
| Rule | 6 | 6 | 6 |
| Parameter | 12 | 12 | 12 |
| Pairwise | 27 | 27 | 27 |
| Selected three-way | 24 | 23 | 25 |
| Fault | 10 | 10 | 10 |

The exact target IDs, exercised counts and gaps are in `coverage_matrix.json` and `coverage_gaps.json`. The two missing triples are BG2/one CB/RV1 and BG2/one CB/RV2 with the chosen short allocation. A planned candidate does not count as GPU evidence.

## Actual GPU observations

Thirty-three cases ran on H20. Twenty passed, ten controlled injections produced the predeclared observed detection, two were inconclusive and one was a known BG component discrepancy. The ten mutation cases each had a clean control. They are described in [fault injection](07_fault_injection.md), including the restricted scope of scrambling and the lack of a separately measured false-alarm rate.

At A=288 and G=768, standalone RV1 produced 138 payload bit errors and a nonzero TB CRC. Independent geometry, segmentation, systematic-bit and rate-matching checks passed. The result is inconclusive because a single nonzero-RV transmission is not covered by a registered independent recovery guarantee. The real feedback selected an RV0 comparison for the next batch; RV0 recovered the payload. A previous source run observed a similar RV2 failure, but that result is not imported into final-source coverage.

BG-R067 measured helper BG1/K=3872 and native BG2/K=3840. A second-batch adjacent control at R=0.671 showed BG1 for both. This supports a limited component-boundary hypothesis and produces a pending-review regression candidate. It does not establish scheduled TB impact or a confirmed product defect.

The eight-frame AWGN sample at Es/N0=0 dB observed 3/8 block errors and BER 89/2304. Its Wilson 95% BLER interval was approximately [0.137, 0.694]. It is `INCONCLUSIVE`, not a performance acceptance result.

## Tests, AI and limitations

The final portable host suite recorded 261 passed and 41 historical-evidence tests deselected. The final source passed 39 selected GPU pytest nodes, including every PUSCH test and selected LDPC Golden, RV, segmentation and fault tests. The earlier full suite recorded 66 passed before the final LDPC adapter changes. The Dashboard rendered the combined sanitized replay in Chromium.

MOCK selected the short-block RV1 candidate and changed its optional execution priority. No new Live API call occurred because no key or model was present. Replay is identified separately. The current run has known/inconclusive observations, no comparable product-version baseline and no real change qualification. No new SDK product defect was confirmed.

The 80 additional case slots are exhausted under conservative accounting. Full parity, a larger A/R/SNR/iteration interaction domain, statistically powered false-alarm and BLER experiments, Live AI, automatic LDPC resume/orphan reconciliation, full approved regression-bank integration and full final-source 66-test regression remain incomplete. The unverified obligations and exact evidence are retained.

The interaction-obligation `requirement_id` currently provides a grouping reference and is not a complete many-to-many requirement mapping for every dimension. Broader theoretical tuple exclusions are not exhaustively enumerated. These are remaining model limitations.
