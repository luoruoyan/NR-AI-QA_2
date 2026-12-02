import copy
import json
import pytest

from nr_ai_qa.qa.runner import load_profiles, validate_case
from nr_ai_qa.regression.provenance import digest


def bundle():
    ids = ['GOLD-QPSK', 'BG-R067', 'BG-R067-ABOVE', 'BG-A3824', 'RV-BG2-3']
    profiles = load_profiles()
    candidates = []
    for cid in ids:
        p = validate_case(profiles[cid]).model_dump(mode='json')
        candidates.append(dict(candidate_id=cid, input_parameters=p, requirement_ids=p['requirement_ids'], coverage_obligations=['O-'+cid],
                               expected_oracles=['native_geometry'], estimated_cost=1,
                               legality_status='LEGAL_COMPONENT_ONLY' if p['test_type']=='bg_probe' else 'LEGAL_SCHEDULED_TB'))
    reqs = {r for c in candidates for r in c['input_parameters']['requirement_ids']}
    return dict(model={'version':'test'}, candidates=candidates,
                requirements=[{'requirement_id':r} for r in sorted(reqs)], obligations=[])


def gpu_row(cid, helper, native):
    candidate = next(c for c in bundle()['candidates'] if c['candidate_id']==cid)
    p = candidate['input_parameters']
    a = {'gpu_execution_started':True, 'native_bg':native, 'sdk_helper_bg':helper,
         'encoded_shape':[10400 if native==2 else 11616, 1], 'cb_shape':[3840 if native==2 else 3872,1],
         'payload_sha256':'5'*64, 'checks':{'native_geometry':True, 'helper_bg_agrees':native==helper}}
    return dict(case_id=cid, candidate_id=cid, input_sha256=digest(p), evidence_id='E-'+cid, record_valid=True,
                qualification={'status':'KNOWN_COMPONENT_DISCREPANCY' if native!=helper else 'PASS','fault':None,
                               'qualified_obligations':['O-'+cid]},
                result=dict(case_id=cid, test_parameters=p, actual_result=a, expected_result={'native_bg':native},
                            status='POTENTIAL_SDK_DEFECT' if native!=helper else 'PASS', SDK_commit='4'*40))


def test_risk_schema_and_replay(tmp_path):
    from nr_ai_qa.ldpc.feedback import advise, validate_risk
    b=bundle()
    r=advise(b,'mock')
    assert r['mode']=='MOCK' and r['priority_ids'] and r['live_calls']==0
    proposal=r['response']
    for change in ({'candidate_id':'FAKE'},{'requirement_ids':['FAKE']},{'oracle':'change'},{'rv':10}):
        bad=copy.deepcopy(proposal); bad['recommendations'][0].update(change)
        assert not validate_risk(bad,r['context'])[0]
    raw=tmp_path/'capture.json'
    raw.write_text(json.dumps({'format_version':1,'prompt_version':r['prompt_version'],'source':'offline_fixture',
        'responses':[{'suite':'ldpc','purpose':'coverage','response':proposal}]}))
    replay=advise(b,'replay',raw)
    assert replay['priority_ids']==r['priority_ids'] and replay['live_calls']==0 and replay['mode']=='RECORDED_REPLAY'


def test_live_unavailable_does_not_claim_call(monkeypatch):
    from nr_ai_qa.ldpc.feedback import advise
    # This host unit test supplies a marked fixture rather than requiring private server reports.
    monkeypatch.setattr('nr_ai_qa.dashboard.ldpc.load_ldpc', lambda: {
        'run_id':'fixture-run', 'investigation':{'anomalies':[]}, 'coverage':{}, 'gaps':[], 'requirements':[]})
    monkeypatch.setattr('nr_ai_qa.ldpc.feedback.verified_historical_evidence', lambda _: ['FIXTURE-EVIDENCE'])
    for k in ['LLM_API_KEY','OPENAI_API_KEY','DASHSCOPE_API_KEY','LLM_MODEL','OPENAI_MODEL']:
        monkeypatch.delenv(k,raising=False)
    a=advise(bundle(),'live')
    assert a['status']=='LIVE_NOT_VERIFIED' and a['live_calls']==0


def test_bg_feedback_discriminates_using_new_observations():
    from nr_ai_qa.ldpc.feedback import investigate
    b=bundle(); base=gpu_row('BG-R067',1,2); control=gpu_row('BG-R067-ABOVE',1,1)
    a=investigate(b,[base],{'BG-R067'},mode='mock',max_llm_calls=1)
    assert 'BG-R067-ABOVE' in a['priority_ids']
    assert a['ai']['accepted'] and a['hypotheses'][0]['status']=='TESTABLE'
    later=investigate(b,[base,control],{'BG-R067','BG-R067-ABOVE'})
    assert later['hypotheses'][0]['status']=='SUPPORTED'
    assert 'BG-R067-ABOVE' not in later['priority_ids']
    assert {r['review_status'] for r in later['regression_candidates']}=={'PENDING_REVIEW'}
    other=copy.deepcopy(control)
    other['result']['actual_result']['sdk_helper_bg']=2
    other['result']['actual_result']['checks']['helper_bg_agrees']=False
    other['result']['status']='POTENTIAL_SDK_DEFECT'
    other['qualification']['status']='VERIFIED_FAIL'
    assert investigate(b,[base,other],set())['hypotheses'][0]['status']=='REFUTED'


def test_nonzero_rv_without_recovery_contract_is_a_contract_review_not_an_anomaly():
    from nr_ai_qa.ldpc.feedback import investigate
    row = gpu_row('GOLD-QPSK', 2, 2)
    row['qualification']['classification_reason'] = 'NONZERO_RV_STANDALONE_RECOVERY_NOT_GUARANTEED'
    row['qualification']['status'] = 'INCONCLUSIVE'
    result = investigate(bundle(), [row], set())
    assert not result['anomalies']
    assert result['contract_reviews'][0]['classification'] == 'STANDALONE_RECOVERY_NOT_GUARANTEED'
    assert result['contract_reviews'][0]['evidence_ids'] == ['E-GOLD-QPSK']


@pytest.mark.parametrize('field,value',[('record_valid',False),('evidence_id',''),('input_sha256','9'*64)])
def test_invalid_record_cannot_create_anomaly_or_asset(field,value):
    from nr_ai_qa.ldpc.feedback import investigate
    row=gpu_row('BG-R067',1,2); row[field]=value
    out=investigate(bundle(),[row],set())
    assert not out['hypotheses'] and not out['regression_candidates']


def test_change_selection_and_source_binding():
    from nr_ai_qa.ldpc.regression import change_plan, compare_ldpc
    plan=change_plan(bundle(),synthetic_paths=['src/nr_ai_qa/adapters/ldpc_adapter.py'])
    assert plan['source']=='SYNTHETIC_CHANGE_SCENARIO' and 'GOLD-QPSK' in plan['mandatory_cases']
    unknown=change_plan(bundle(),synthetic_paths=['unknown/path'])
    assert unknown['status']=='IMPACT_REVIEW_REQUIRED'
    row=gpu_row('BG-R067',1,2)
    assert compare_ldpc(None,row)['status']=='NO_BASELINE'
    assert compare_ldpc(row,row)['status']=='INCOMPARABLE'


def test_zero_live_budget_never_calls_provider(monkeypatch):
    from nr_ai_qa.ldpc.feedback import advise
    monkeypatch.setenv('LLM_API_KEY', 'placeholder-for-host-test')
    monkeypatch.setenv('LLM_MODEL', 'example-model')
    result = advise(bundle(), 'live', max_llm_calls=0)
    assert result['status'] == 'BUDGET_EXHAUSTED'
    assert result['live_calls'] == 0 and result['calls'] == []


def test_zero_live_budget_does_not_read_private_evidence(monkeypatch):
    from nr_ai_qa.ldpc.feedback import advise
    def forbidden():
        raise AssertionError('zero budget must not inspect historical evidence')
    monkeypatch.setattr('nr_ai_qa.dashboard.ldpc.load_ldpc', forbidden)
    result = advise(bundle(), 'live', max_llm_calls=0)
    assert result['status'] == 'BUDGET_EXHAUSTED'
    assert result['live_calls'] == 0 and result['calls'] == []
