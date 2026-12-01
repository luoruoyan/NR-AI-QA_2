# Evidence inventory

PUSCH: existing sanitized replay `data/replay/current/snapshot.json`; archived raw coverage and qualification under the older server's `reports/coverage_v2/v22-20261127/`. The snapshot's coverage SHA-256 was checked against the original. Its 114 verified obligations are each present in either the archived historical requalification records or the 15 new qualification records. Treat the data as a historical scoped result; do not transfer it to a different source version.

LDPC: `reports/ldpc_v1/e2e-final-coverage-20261130-r2/` and `e2e-final-faults-20261130-r2/`, core runtime qualified against source `45b2f506ba04a096b7bdfe485a66425e1e477f083e14c94db972e34d02d1a5b6`; `reports/ldpc_e2e/verified-current-20261130-r4/` contains evidence-indexed combined coverage. `data/replay/ldpc_e2e/` contains the sanitized public summary and hash.

AI requests and responses remain private. Only model, mode, hashes, token usage, validation and decision summaries may be projected to public replay. Raw IQ, NPZ, SDK, credentials and private logs are excluded. Missing records must remain DATA_NOT_AVAILABLE.
