# Known limitations

- Current consolidated Python source has not been GPU requalified. The full current-source GPU pytest suite has not run.
- Automatic interrupted GPU batch resume remains unverified; uncertain orphans require human review.
- The PUSCH malformed-IQ test requires CuPy and SDK libraries even though it rejects input before receiver creation. It fails in a pure portable host lacking CuPy; it passed in the pinned container with GPU devices explicitly unavailable.
- BG scheduled-path impact is unknown; RV1 single-transmission recoverability is inconclusive.
- Fault false-alarm rate is not estimable from one clean control; noise BLER is statistically inconclusive.
- TDL/CDL, complete parity matrices and full NR conformance are outside scope.
- No real product repair has been verified. Historical private evidence and NVIDIA SDK are not distributed.
- Repository-level distribution license has not been established; rights review remains necessary.
