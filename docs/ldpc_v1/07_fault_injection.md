# Controlled faults

The final same-source batch exercised all eight requested fault families plus two previously implemented mutations. Each case has one seeded clean control and one injected run. The output arrays are saved on the server, re-read and compared by the qualifier, and bound by SHA-256. They demonstrate detection under the specified configurations, not a population-level detection rate or a product defect.

| Case | Actual observation |
| --- | --- |
| TB CRC flip | One CRC bit changed, TB CRC rejected, payload errors 0 |
| CB CRC flip | One CB CRC bit changed, first CB CRC rejected |
| RV mismatch | TX RV0/RX RV1, 1110 de-rate-matched entries differed |
| LLR sign | 768 LLR entries changed sign |
| LLR zero | 768 LLR entries changed to zero |
| Filler corruption | One encoder input filler bit changed and the filler check detected it |
| CB reorder | 1948 checker-input bits differed after swapping two CBs |
| Scrambling mismatch | TX cinit 0/RX cinit 1, 340 de-rate-matched entries differed |
| Existing RM flip | One rate-matched bit changed; decoder recovered payload |
| Existing payload flip | One decoded payload bit changed; TB CRC rejected |

For all receive-side faults the clean and injected paths share the original payload and pre-injection signal. The filler fault is injected before encoding, so the transmitted signal changes while the source payload remains the same. For scrambling, the independent reference checks the **unscrambled** rate-matching bits and the payload/CRC; the mismatch detection compares real SDK de-rate-matcher outputs. It does not establish complete Gold-sequence conformance.

Clean path validity is not a separately sampled clean-versus-clean false-alarm experiment. False-alarm rate is `INSUFFICIENT_EVIDENCE`.
