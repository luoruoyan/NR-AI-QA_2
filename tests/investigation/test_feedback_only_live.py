import pytest

from scripts.ai_feedback_closed_loop import validate_feedback, make_scoped_updates


def test_feedback_requires_known_evidence_and_does_not_request_gpu():
    proposal = {'assessments': [{'hypothesis_id': 'H-NOISE-LLR-SCALING',
                                 'evidence_ids': ['E-LLR-REPLAY'],
                                 'claim_ids': ['SCALED_RECOVERS_22_42', 'SCALED_FAILS_24'],
                                 'interpretation': 'POSSIBLE_IN_SCOPE'}],
                'additional_gpu_request': 'NONE'}
    accepted = validate_feedback(proposal, {'E-LLR-REPLAY'})
    assert accepted['assessments'][0]['hypothesis_id'] == 'H-NOISE-LLR-SCALING'
    proposal['assessments'][0]['evidence_ids'] = ['E-UNKNOWN']
    with pytest.raises(ValueError, match='evidence'):
        validate_feedback(proposal, {'E-LLR-REPLAY'})


def test_feedback_cannot_authorize_new_execution_or_a_bug_verdict():
    proposal = {'assessments': [{'hypothesis_id': 'H-NOISE-LLR-SCALING',
                                 'evidence_ids': ['E-LLR-REPLAY'],
                                 'claim_ids': ['SCALED_RECOVERS_22_42'],
                                 'interpretation': 'POSSIBLE_IN_SCOPE'}],
                'additional_gpu_request': 'NONE'}
    with pytest.raises(ValueError, match='mixed'):
        validate_feedback(proposal, {'E-LLR-REPLAY'})
    proposal['assessments'][0]['claim_ids'].append('SCALED_FAILS_24')
    proposal['additional_gpu_request'] = 'RUN_GPU'
    with pytest.raises(ValueError):
        validate_feedback(proposal, {'E-LLR-REPLAY'})


def test_order_effect_cannot_be_claimed_as_supported_without_control():
    proposal = {'assessments': [{'hypothesis_id': 'H-NOISE-ORDER-EFFECT',
                                 'evidence_ids': ['E-ORDER', 'E-PROCESS'],
                                 'claim_ids': ['REVERSED_PERSISTS', 'ISOLATED_PERSISTS'],
                                 'interpretation': 'POSSIBLE_IN_SCOPE'}],
                'additional_gpu_request': 'NONE'}
    with pytest.raises(ValueError, match='order'):
        validate_feedback(proposal, {'E-ORDER', 'E-PROCESS'})


def test_deterministic_update_preserves_mixed_sample_outcome():
    actual = {22: {'clean': 3, 'biased': 0, 'scaled_clean': 0},
              24: {'clean': 2, 'biased': 0, 'scaled_clean': 3},
              42: {'clean': 2, 'biased': 0, 'scaled_clean': 0}}
    result = make_scoped_updates(actual)
    assert result['root_cause'] == 'INCONCLUSIVE'
    assert result['scaled_clean_recovers'] == [22, 42]
    assert result['scaled_clean_not_recovered'] == [24]
    assert result['population_conclusion'] == 'NOT_ASSESSED'
