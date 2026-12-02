# AI decisions

The snapshot preserves genuine prior Live decisions, their validated candidates, source digests, selected plan IDs and observed GPU results. The earlier Live recommendation included `GENERATED-GOLD-QPSK-RV1` and `BG-R067`; the historical plan executed both. Relative to the recorded RV0 control, the selected RV case changes RV from 0 to 1; this is a coverage comparison, not a product-bug claim. The two later diagnostic responses were rejected by schema validation and did not trigger execution.

The new GPU batches used deterministic selection / mock mode with zero new Live API calls. A historical Live response is never presented as a new call.
