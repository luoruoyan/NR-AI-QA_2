"""Public CPU tests. Selected coverage means reachability by a planned input."""
from collections import Counter
from copy import deepcopy
from itertools import product

import pytest

from nr_ai_qa.ldpc.model import build_model, select_batch, verify_candidate, verify_selection


@pytest.fixture(scope="module")
def bundle():
    return build_model()


def one(bundle, case_id):
    return next(c for c in bundle["candidates"] if c["candidate_id"] == case_id)


def test_requirements_have_local_ids_and_sources(bundle):
    by_id = {r["requirement_id"]: r for r in bundle["requirements"]}
    for obligation in bundle["obligations"]:
        requirement = by_id[obligation["requirement_id"]]
        assert requirement["clause"] and requirement["independent_oracle"]
        assert obligation["required_checks"]
    assert by_id["R-SEG"]["release_version"] == "17.13.0"
    assert "5.2.2" in by_id["R-SEG"]["clause"]
    assert by_id["P-PARITY"]["coverage"] == "pending"


@pytest.mark.parametrize("name,classification,bg", [
    ("GOLD-QPSK", "LEGAL_SCHEDULED_TB", 2),
    ("GOLD-BG1", "LEGAL_SCHEDULED_TB", 1),
    ("BG-R067", "LEGAL_COMPONENT_ONLY", 2),
    ("FAULT-RM-FLIP", "LEGAL_CONTROLLED_FAULT", 2),
])
def test_legal_modes(bundle, name, classification, bg):
    record = one(bundle, name)
    assert record["legality_status"] == classification
    assert verify_candidate(record)["bg"] == bg


@pytest.mark.parametrize("field,value", [("rv", 4), ("num_prbs", 0), ("g", 777), ("tb_size", 3823)])
def test_input_tampering_rejected(bundle, field, value):
    candidate = deepcopy(one(bundle, "GOLD-QPSK"))
    candidate["input_parameters"][field] = value
    with pytest.raises(ValueError):
        verify_candidate(candidate)


@pytest.mark.parametrize("field,value", [
    ("k", 1), ("z", 0), ("input_dtype", "float32"), ("input_shape", [1, 1]), ("g", 1),
])
def test_derived_fields_recomputed(bundle, field, value):
    candidate = deepcopy(one(bundle, "GOLD-QPSK"))
    candidate["derived_parameters"][field] = value
    with pytest.raises(ValueError):
        verify_candidate(candidate)


def test_component_cannot_claim_scheduled(bundle):
    candidate = deepcopy(one(bundle, "BG-R067"))
    candidate["legality_status"] = "LEGAL_SCHEDULED_TB"
    with pytest.raises(ValueError):
        verify_candidate(candidate)


def test_independent_projection_counts(bundle):
    c = [x for x in bundle["candidates"] if x["legality_status"] == "LEGAL_SCHEDULED_TB"]
    rows = [x["derived_parameters"] for x in c]
    counts = Counter(o["category"] for o in bundle["obligations"])
    for category, key in [("PAIRWISE", "pairs"), ("SELECTED_THREEWAY", "triples")]:
        denominator = 0
        for fields in bundle["model"][key]:
            denominator += len({tuple(row[k] for k in fields) for row in rows})
        assert counts[category] == denominator
    for entry in bundle["infeasible"]:
        assert entry["reason"] and entry["status"] == "INFEASIBLE"
        assert not any(all(row[k] == v for k,v in entry["predicate"].items()) for row in rows)


def test_false_claims_and_duplicate_cases(bundle):
    candidate = one(bundle, "GOLD-QPSK")
    actual = verify_selection(bundle, ["GOLD-QPSK"])
    assert actual == sorted(candidate["coverage_obligations"])
    edited = {**bundle, "candidates": [dict(candidate, coverage_obligations=["FAKE"])]}
    assert verify_selection(edited, ["GOLD-QPSK"]) == actual
    for ids in [["unknown"], ["GOLD-QPSK", "GOLD-QPSK"]]:
        with pytest.raises(ValueError):
            verify_selection(bundle, ids)


def test_all_obligations_have_legal_witness_and_one_row_budget_is_partial(bundle):
    ids = {o["obligation_id"] for o in bundle["obligations"]}
    supported = {o["obligation_id"] for o in bundle["obligations"] if o.get("support") != "UNSUPPORTED_SDK_HOOK"}
    assert set(verify_selection(bundle, [c["candidate_id"] for c in bundle["candidates"]])) == supported
    selected = select_batch(bundle["candidates"], ids, 1)
    assert len(selected) == 1 and set(verify_selection(bundle, selected)) < ids
    assert select_batch(bundle["candidates"], [], 4) == []
    assert select_batch(bundle["candidates"], ids, 0) == []


def test_each_controlled_mutation_has_own_objective(bundle):
    faults = [row for row in bundle["obligations"] if row["category"] == "FAULT"]
    assert len(faults) == 10
    for row in faults:
        assert row["required_checks"] == ["paired_fault_detection"]
        witnesses = [c for c in bundle["candidates"] if row["obligation_id"] in c["coverage_obligations"]]
        if row.get("support") == "UNSUPPORTED_SDK_HOOK":
            assert not witnesses
        else:
            assert witnesses and all(c["legality_status"] == "LEGAL_CONTROLLED_FAULT" for c in witnesses)


def test_generated_rv_cases_are_new_complete_legal_inputs(bundle):
    generated = [c for c in bundle['candidates'] if c['candidate_id'].startswith('GENERATED-')]
    assert len(generated) == 16
    assert {c['derived_parameters']['rv'] for c in generated} == {0, 1, 2, 3}
    for candidate in generated:
        assert verify_candidate(candidate) == candidate['derived_parameters']
