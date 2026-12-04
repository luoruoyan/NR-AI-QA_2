import pytest
from scripts.persist_feedback_closeout import build_closeout, link_scoped_alternative
from nr_ai_qa.investigation.followup import FollowupStore


def test_feedback_closeout_is_bounded_and_does_not_claim_root_cause():
    feedback = {'mode': 'LIVE', 'status': 'LIVE_FEEDBACK_VALIDATED', 'gpu_scheduled': False,
                'accepted_feedback': {'assessments': [{'hypothesis_id': 'H-NOISE-ORDER-EFFECT',
                    'evidence_ids': ['E-ORDER', 'E-PROCESS'],
                    'claim_ids': ['REVERSED_PERSISTS', 'ISOLATED_PERSISTS'],
                    'interpretation': 'INCONCLUSIVE'}], 'additional_gpu_request': 'NONE'},
                'deterministic_updates': {'root_cause': 'INCONCLUSIVE', 'population_conclusion': 'NOT_ASSESSED'},
                'evidence_sha256': {'E-ORDER': 'a', 'E-PROCESS': 'b'}}
    result = build_closeout(feedback)
    assert result['feedback_cycle'] == 'COMPLETE_IN_SCOPE'
    assert result['investigation_root_cause'] == 'INCONCLUSIVE'


def test_replay_or_failed_feedback_cannot_close_live_cycle():
    with pytest.raises(ValueError):
        build_closeout({'mode': 'REPLAY', 'status': 'LIVE_FEEDBACK_VALIDATED'})


def test_alternative_is_linked_without_claiming_original_experiment_executed(tmp_path):
    store = FollowupStore(tmp_path / 'followup.sqlite')
    store.record('issue', 'PUSCH', 'proposal', 1, 'PROPOSAL_ACCEPTED', next_action='check')
    store.advance('issue', 'EXPERIMENT_BLOCKED', reason='MODULE_UNAVAILABLE', next_action='find alternative', evidence=[])
    link_scoped_alternative(store, 'issue', 'proposal', 'PUSCH', 'alternative-run')
    rows = store.list('OPEN_INVESTIGATIONS')
    assert rows[0]['blocking_reason'] == 'SCOPED_ALTERNATIVE_EXECUTED'
    assert '原建议并未标记为执行' in rows[0]['next_action']
    assert store.list('COMPLETED_DIAGNOSTICS') == []
