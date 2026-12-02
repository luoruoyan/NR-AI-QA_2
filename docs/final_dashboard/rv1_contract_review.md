# RV1 test contract review

The recorded A=288, G=768, RV1 experiment observed 138 payload bit errors and a nonzero TB CRC. The declared independent rate matching bit check passed. Its original record still carries its original status and SHA-256 `36a762bdf9d0c6af76b134e6eecaddc55f33835875742f79303bd0bac65e0e6f`; the current interpretation is `STANDALONE_RECOVERY_NOT_GUARANTEED`, not a confirmed decoder defect.

From the actual independent index calculation: BG=2, Zc=40, Ncb=2000, k0=520, E=768; selected unique systematic positions=0, parity positions=768, repeated selections=0, skipped filler positions=96, initially punctured positions=80, unselected non-filler circular-buffer positions=1136. These counts describe this configuration, not every RV1. A different G=2400 RV1/RV2 configuration recovered; it does not prove the G=768 contract.

The pinned pyAerial exposes NDI and lower-level PUSCH HARQ buffer pointers; the inspected high-level PUSCH wrapper allocates and frees its buffers within a call. No test here established same-TB process identity, buffer lifetime and actual cross-transmission LLR combining. `HARQ_COMBINING_NOT_VERIFIED` is not an assertion that the SDK lacks HARQ support.
