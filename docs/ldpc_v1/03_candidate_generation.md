# Candidate generation

The generator loads existing profiles and creates four RV variants for each of four validated parent allocations, plus eight controlled-fault candidates from valid parent inputs. It uses the project's `validate_case` and recomputes geometry through the independent oracle. A second check recomputes each selected candidate's input, BG, C, K, Zc, filler, G, Qm, input type and shape. Component probes carry `LEGAL_COMPONENT_ONLY`; faults carry `LEGAL_CONTROLLED_FAULT`. A greedy selection uses marginal uncovered obligations and a fixed cost. The verifier recomputes each target predicate from the actual normalized selected input, rather than trusting a candidate's declared coverage list.

The profile is bounded and is not an enumeration of every legal LDPC configuration. The validation rejection list contains actual generated candidates rejected during the build; unsupported test actions are separately reported.
