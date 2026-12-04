import pytest

from nr_ai_qa.investigation.followup import FollowupStore


def test_rejection_survives_restart_and_cannot_close_without_resolution(tmp_path):
    path=tmp_path/'followups.sqlite'
    store=FollowupStore(path)
    store.record('noise', 'PUSCH', 'proposal-1', 1, 'PROPOSAL_REJECTED_FORMAT',
                 reason='SCHEMA_ERROR', next_action='repair structure')
    assert FollowupStore(path).list('UNPROCESSED_REJECTIONS')[0]['next_action']=='repair structure'
    with pytest.raises(ValueError):
        store.advance('noise', 'RESOLVED', next_action='', evidence=[])


def test_blocked_accepted_proposal_is_not_execution(tmp_path):
    store=FollowupStore(tmp_path/'followups.sqlite')
    store.record('bg', 'LDPC', 'proposal-2', 1, 'PROPOSAL_ACCEPTED', next_action='check capability')
    store.advance('bg','EXPERIMENT_BLOCKED',reason='DIAGNOSTIC_UNAVAILABLE',next_action='install supported capability',evidence=[])
    assert store.list('COMPLETED_DIAGNOSTICS')==[]
    assert store.list('BLOCKED_INVESTIGATIONS')[0]['blocking_reason']=='DIAGNOSTIC_UNAVAILABLE'


def test_hypothesis_update_requires_experiment_evidence(tmp_path):
    store=FollowupStore(tmp_path/'followups.sqlite')
    store.record('bg', 'LDPC', 'proposal-2', 1, 'PROPOSAL_ACCEPTED', next_action='prepare plan')
    with pytest.raises(ValueError):
        store.advance('bg','HYPOTHESIS_UPDATED',next_action='review',evidence=[])


def test_caller_cannot_claim_evidence_is_verified_using_boolean(tmp_path):
    store=FollowupStore(tmp_path/'followups.sqlite')
    store.record('bg','LDPC','p',1,'PROPOSAL_ACCEPTED',next_action='prepare')
    store.advance('bg','EXPERIMENT_READY',next_action='launch',evidence=[])
    store.advance('bg','EXPERIMENT_RUNNING',next_action='wait',evidence=[])
    store.advance('bg','EVIDENCE_REVIEW',next_action='verify',evidence=[])
    with pytest.raises((TypeError,ValueError)):
        store.advance('bg','HYPOTHESIS_UPDATED',next_action='review',evidence=['invented'],evidence_verified=True)


def test_revisions_are_immutable_and_require_monotonic_increment(tmp_path):
    store=FollowupStore(tmp_path/'followups.sqlite')
    store.record('noise','PUSCH','proposal-1',1,'PROPOSAL_REJECTED_FORMAT',reason='schema',next_action='revise')
    with pytest.raises(ValueError):
        store.record('noise','PUSCH','proposal-1',1,'PROPOSAL_ACCEPTED',next_action='run')
    store.record('noise','PUSCH','proposal-1',2,'PROPOSAL_REJECTED_DISCRIMINATION',reason='not discriminating',next_action='redesign')
    assert len(store.revisions('noise'))==2


def test_ai_workflow_preserves_invalid_response_and_records_followup(tmp_path):
    from nr_ai_qa.investigation.ai_investigator import ask
    class Client:
        mode='live'
        def __init__(self): self.calls=[]
        def request(self,*args):
            self.calls.append({'mode':'live'})
            return {'recommendations':[{'unexpected':'invalid'}], 'explanation':'x'}
        def validated(self,*args): pass
    store=FollowupStore(tmp_path/'followups.sqlite')
    result=ask(Client(),{}, {},followup_store=store,investigation_id='noise',proposal_id='proposal-1')
    assert result['response']['recommendations']==[{'unexpected':'invalid'}]
    assert store.list('UNPROCESSED_REJECTIONS')[0]['next_action']
