# Source traceability

`final_source_manifest.json` lists current Python files, hashes, conservative static dependencies and whether individual file hashes match the recorded GPU source. `scenario_code_map.json` is a static reachability approximation, not a complete runtime import trace. `runtime_source_traceability.json` identifies the observed GPU worker entrypoint, historical source manifests, pytest collection and native runtime record. The NVIDIA SDK is external and not distributed.
