# Repository and SDK boundary

The working repository is NR-AI-QA_2. Git returned git@github.com:luoruoyan/NR-AI-QA_2.git for both remotes, main as the remote default and 226b25fa48ad56ef77f7dc5228e316b361e11047 as local and remote HEAD before development. The initial status had no changes. The server already had the pinned SDK and Python dependencies installed outside this checkout. Ignored local mount links expose those installations to the existing launcher. No SDK, historical report or private BG diagnostic was imported.

| Area | Existing source | Measured or inspected behavior |
| --- | --- | --- |
| Input and independent expectations | src/nr_ai_qa/schemas/ldpc_case.py, qa/oracle.py, specs/ldpc_requirements.yaml | Strict schema, scheduled TBS, CRC polynomials, CB geometry, systematic bits, circular rate-matching/interleaving, ideal constellation and payload comparison |
| GPU | scripts/run_qa_container.sh, src/nr_ai_qa/qa/runner.py, adapters/ldpc_adapter.py | CLI → validate_case → QaRunner.execute_case → PyAerialLdpcAdapter → inspect_frame. One CUDA stream, full buffer, one layer. CrcEncoder/Checker implement segmentation/reassembly as part of their APIs. |
| Tests | configs/ldpc_profiles.yaml, tests/ldpc/ | Golden BG1/BG2, boundary, segmentation, RV, AWGN, two controlled changes already present. BG-R067 is a component profile. Extended parity table probe is private and absent. |
| Planning and feedback | ai/llm_client.py, coverage/, investigation/, regression/ under src/nr_ai_qa | Existing three-mode transport, PUSCH-specific combination/probe assumptions, fixed experiment catalog and evidence-bound regression policies. |
| Public replay | src/nr_ai_qa/dashboard/app.py, data/replay/current/ | Historical PUSCH coverage, BG finding, regression cases and known limitations. No private raw arrays. |
| Core runtime policy | src/nr_ai_qa/regression/core_provenance.py | Requires H20, pinned SDK/image, runtime and loaded primary library SHA-256. |

Host GPU enumeration returned NVIDIA H20, CC 9.0, driver 580.126.09 and 97871 MiB. The pre-development Golden QPSK smoke ran through the fixed container and passed in 5.29 s. Python tests/ldpc/test_golden_cases.py checked recovered bits, TB CRC, segmented CRC and rate matching. The container reported the expected cuPHY, cuPHY LDPC and CUDA libraries. The run directory contains the final process library digests and live API signatures.

## Remote update during development

The remote default branch advanced to `322ad23de2c48b9ce6fcebc75b83eba41e2c3ab6` during this task. Its only change after the starting commit is README wording. The working README incorporates that remote change plus this task's LDPC section. The local feature branch still has the starting commit as its parent and needs a proper integration with remote main before publication.
