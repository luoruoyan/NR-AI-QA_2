import hashlib
import json
import pytest
from nr_ai_qa.ldpc.feedback import validate_risk, compact_live_candidates, qualify_risk_recommendations, verified_historical_evidence


def proposal(evidence):
    return {'model_sha256': 'model', 'recommendations': [{'candidate_id': 'C1',
        'requirement_ids': ['R-BG'], 'reason': 'boundary', 'priority': 'HIGH',
        'evidence_ids': evidence, 'risk_id': 'RISK-1', 'affected_parameters': ['BG'],
        'proposed_test_template': 'C1', 'expected_information_gain': 'boundary control',
        'estimated_cost': 'one case'}]}


def test_live_risk_rejects_fabricated_evidence():
    context = {'model_sha256': 'model', 'candidates': [{'candidate_id': 'C1', 'requirement_ids': ['R-BG']}],
               'allowed_evidence_ids': ['evidence/actual'], 'require_evidence': True}
    assert validate_risk(proposal(['evidence/actual']), context)[0]
    assert not validate_risk(proposal(['evidence/fabricated']), context)[0]
    assert not validate_risk(proposal([]), context)[0]


def test_live_context_prioritizes_real_gaps_without_fabricating_candidates():
    candidates = [{'candidate_id': 'other', 'coverage_obligations': []},
                  {'candidate_id': 'gap', 'coverage_obligations': ['T1']},
                  {'candidate_id': 'BG-R067', 'coverage_obligations': []}]
    selected = compact_live_candidates(candidates, ['T1'], 2)
    assert selected[0]['candidate_id'] == 'gap'
    assert len(selected) == 2
    assert {x['candidate_id'] for x in selected} <= {x['candidate_id'] for x in candidates}


def test_one_invalid_recommendation_does_not_promote_it_or_hide_valid_one():
    context = {'model_sha256': 'model', 'candidates': [{'candidate_id': 'C1', 'requirement_ids': ['R-BG']},
        {'candidate_id': 'C2', 'requirement_ids': ['R-BG']}], 'allowed_evidence_ids': ['evidence/actual'],
        'require_evidence': True, 'budget': {'max_recommendations': 3}}
    raw = proposal(['evidence/actual'])
    invalid = dict(raw['recommendations'][0], candidate_id='C2', proposed_test_template='C2', evidence_ids=[])
    raw['recommendations'].append(invalid)
    accepted, rejected = qualify_risk_recommendations(raw, context)
    assert [x['candidate_id'] for x in accepted] == ['C1']
    assert rejected == [{'candidate_id': 'C2', 'reason': 'EVIDENCE_OR_DISCRIMINATOR_INVALID'}]


def test_evidence_must_match_aggregate_and_original_bytes(tmp_path):
    run = tmp_path / 'reports/ldpc_v1/historical'
    run.mkdir(parents=True)
    evidence = tmp_path / 'reports/ldpc_v1/actual.json'
    result = {'actual_result': {'gpu_execution_started': True}}
    evidence.write_text(json.dumps(result))
    rows = [{'evidence_id': 'reports/ldpc_v1/actual.json', 'record_valid': True, 'result': result,
             'evidence_sha256': hashlib.sha256(evidence.read_bytes()).hexdigest()}]
    (run / 'gpu_results.json').write_text(json.dumps(rows))
    (run / 'run_artifact_hashes.json').write_text(json.dumps({'gpu_results.json': hashlib.sha256((run/'gpu_results.json').read_bytes()).hexdigest()}))
    snapshot = {'run_id':'historical', 'investigation':{'anomalies':[{'evidence_ids':['reports/ldpc_v1/actual.json']}]}}
    assert verified_historical_evidence(snapshot, tmp_path) == ['reports/ldpc_v1/actual.json']
    evidence.write_text('{}')
    with pytest.raises(ValueError):
        verified_historical_evidence(snapshot, tmp_path)
