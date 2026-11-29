# Declared coverage model

`specs/coverage_models/ldpc.yaml` declares the domain and independent observation requirements. `nr_ai_qa.ldpc.model` constructs the current denominators from the bounded, schema-validated named profiles and their generated RV variants. The dimensions are BG, CB count, RV and Qm. Pairs are BG×RV, BG×CB count, RV×Qm and CB count×Qm. Triples are BG×RV×CB count and BG×CB count×Qm. Only values with a complete legal scheduled witness enter these interaction denominators. Other requested interactions, continuous rates, channel points and full NR operation are outside this first declared matrix.

Planned input reachability, actual GPU exercise and per-obligation verification are separate. The eight requested fault families and two previously implemented controls are explicit targets. Each is verified only after its paired clean and injected observations qualify. This scope does not establish full 3GPP conformance or parity conformance.
