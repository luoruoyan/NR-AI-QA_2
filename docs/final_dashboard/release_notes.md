# Release notes

Corrects the standalone RV1 contract, separates current and historical evidence, adds independently checked LDPC parameter matrices, shows Live-decision provenance and preserves unassessed gates. The current LDPC scope has 31 evidence-qualified GPU records; PUSCH has three passed pytest nodes, of which two retain case JSON, without a completed Core Runtime qualification. No model calls were made for these new batches.

Known limits: incomplete PUSCH current-source qualification, unverified HARQ combining and automatic GPU crash recovery, no full current-source GPU pytest regression, pending BG candidate, inconclusive noise statistics and no product-change qualification.
