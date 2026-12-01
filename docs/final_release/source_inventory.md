# Source inventory: audit before consolidation

The working checkout is `NR-AI-QA_2`, remote `git@github.com:luoruoyan/NR-AI-QA_2.git`, HEAD `b74782733cdcfc84b7af60ac26f9bdfb99e07bf4`. The worktree already contains uncommitted LDPC, dashboard, test, and report changes. They must be preserved. The SDK is read-only and excluded from publication.

PUSCH execution enters `qa/runner.py`, dispatches to `adapters/pusch_adapter.py` and `qa/pusch_oracle.py`; LDPC enters `ldpc/cli.py` / `ldpc/gpu_worker.py`, then `qa/runner.py`, `adapters/ldpc_adapter.py` and `qa/oracle.py`. Shared planning, investigation, regression and dashboard are separate existing packages. The detailed machine inventory will distinguish static reachability from observed execution. A source manifest alone is not proof that a Python module was imported.

No source is classified removable merely because of a historical version in its name. Optional BG diagnostics have a separate rights limitation. No historical report or SDK file is deleted by this iteration.

The current inventory contains 125 Python source files. The machine-readable scenario map reports declared ownership separately from static transitive reachability: the shared runner can import both adapters, so a transitive import alone must not reclassify a PUSCH-specific or LDPC-specific module as shared. Per-module runtime Python import records were not captured by the historical GPU runs and remain `PYTHON_IMPORT_NOT_RECORDED`; the LDPC GPU worker entrypoint and native runtime records are explicitly linked. No code files were removed because the available evidence did not prove them safe to remove.
