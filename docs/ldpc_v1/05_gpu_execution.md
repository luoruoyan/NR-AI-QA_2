# H20 execution

The final tested source is bound to `ldpc-final-20261129-r5` and `ldpc-final-20261129-r6`. Their independently checked results are combined in `ldpc-final-20261129-verified-r2`. Source manifest SHA-256 is `d827f8f633de447e264f822cd57aa3e4d7603380845c52a34f28bfe0d00edf82`, and both batches report `CORE_RUNTIME_QUALIFIED` under `NRQA-CORE-EXECUTION-V1`.

The combined run contains 33 real GPU cases, including 10 paired controlled-fault cases. Both source manifests, plans, inputs, per-case JSON, SDK probe values, saved paired arrays and library hashes are checked before combining. The code and SDK were unchanged between the runs. The independent merge uses `scripts/combine_ldpc_evidence.py`, whose hash and component runs are recorded in `aggregation_manifest.json`. Component file hashes are in `component_run_manifests.json`.

The later authorization covered 80 case slots. Seven controlled-fault smoke cases, one scrambling smoke, 30 in r5, three in r6 and 39 selected legacy pytest nodes total 80. This conservative accounting treats every pytest node as one slot. Fault cases run both a clean and an injected GPU frame. The eight-frame AWGN case uses its separately configured TB budget. The 39 pytest nodes include all 18 PUSCH tests and 21 LDPC selected tests. The earlier full 66-test result preceded the newest LDPC adapter changes.

Reproduction on a configured server uses a fresh run ID and a new GPU budget:

```bash
export PYTHONPATH=src:/path/to/host-dependencies
python3 -m nr_ai_qa.ldpc.cli plan --run-id UNIQUE_RUN_ID --mode mock
python3 -m nr_ai_qa.ldpc.cli execute --run-id UNIQUE_RUN_ID --max-cases 30 --max-gpu-seconds 900 --max-rounds 3 --max-tb 16 --max-llm-calls 4
python3 -m nr_ai_qa.ldpc.replay --run-id UNIQUE_RUN_ID
```

The launcher expects an installed SDK and stage1 dependencies. Completed batches are checkpointed. Automatic orphan reconciliation and resuming this LDPC runner remain unimplemented.
