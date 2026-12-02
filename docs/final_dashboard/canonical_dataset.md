# Canonical evidence dataset

`data/replay/final_release/snapshot.json` is the common offline registry for the five pages, protected by the adjacent SHA-256. `final_test_suite_manifest.json` contains only actual per-case records with checked hashes. LDPC: 31 distinct current-source GPU case records, with separate frozen plans and matching provenance. PUSCH: two current-source GPU case JSON records whose Core Runtime policy is not yet evaluated; the third passed pytest node lacks per-case JSON. The current PUSCH qualified coverage matrix is unavailable, not zero or 100%.

Counts distinguish cases, pytest nodes, GPU slots and obligations. Historical coverage is preserved as a separate source scope. The current-run budget ledger reports 196 of 200 authorized slots consumed, including repeated runs and paired fault paths; 4 remain.
