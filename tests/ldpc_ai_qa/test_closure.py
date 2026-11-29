import copy
import pytest
from nr_ai_qa.ldpc.closure import build_closure_candidates, audit_gaps, inspect_rv_arrays
from nr_ai_qa.ldpc.model import build_model, verify_candidate


def test_generated_rv_targets_keep_old_denominator():
    bundle = build_model()
    original = len(bundle['obligations'])
    cases = build_closure_candidates(bundle)
    assert {c['input_parameters']['rv'] for c in cases} == {1, 2}
    assert all(verify_candidate(c)['bg'] == 2 for c in cases)
    assert all(c['derived_parameters']['count'] == 1 and c['derived_parameters']['g'] > 768 for c in cases)
    assert len(bundle['obligations']) == original
    assert all(any('SELECTED_THREEWAY-bg-2__rv-' in x for x in c['coverage_obligations']) for c in cases)


def test_independent_candidate_rejects_changed_derived_geometry():
    c = build_closure_candidates(build_model())[0]
    c = copy.deepcopy(c)
    c['derived_parameters']['k'] += 1
    with pytest.raises(ValueError):
        verify_candidate(c)


@pytest.mark.historical_evidence
def test_gaps_distinguish_exercised_from_unexecuted():
    report = audit_gaps()
    gaps = {x['rv']: x for x in report['targets']}
    assert gaps[1]['historical_state'] == 'EXERCISED_UNQUALIFIED'
    assert gaps[2]['historical_state'] == 'NOT_EXERCISED'
    assert all(x['classification'] == 'FEASIBLE_UNVERIFIED' for x in gaps.values())


@pytest.mark.historical_evidence
def test_inspect_rv_fails_closed_on_input_hash_tampering():
    from pathlib import Path
    import json
    root = Path('reports/ldpc_v1/ldpc-final-20261129-verified-r2')
    records = json.loads((root / 'gpu_results.json').read_text())
    row = next(x for x in records if x['case_id'] == 'GENERATED-GOLD-QPSK-RV1')
    row['input_sha256'] = '0' * 64
    with pytest.raises(ValueError):
        inspect_rv_arrays(row, Path('reports/ldpc_v1/ldpc-final-20261129-r5/round_01/evidence/GENERATED-GOLD-QPSK-RV1.npz'))
