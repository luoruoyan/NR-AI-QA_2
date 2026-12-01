from nr_ai_qa.ldpc.diagnostics import validate_diagnostic
from nr_ai_qa.investigation.experiments import catalog


def test_fake_evidence_and_non_discriminating_advice_rejected():
    context = {'allowed_experiment_ids':['BG-DECODER'], 'allowed_evidence_ids':['actual-evidence'],
               'budget':{'gpu_seconds':90, 'tb':1}}
    proposal = {'recommendations':[{'anomaly_id':'BG-R067','hypothesis_ids':['H-BG-DECODER-SLICE'],
        'evidence_ids':['fake'],'experiment_id':'BG-DECODER','action_type':'INDEPENDENT_SDK_PROBE',
        'expected_discriminator':'Compare raw and wrapper slice output.',
        'required_oracle_ids':['DECODER_SLICE','PAYLOAD_CRC']}], 'explanation':'fixture'}
    accepted, rejected = validate_diagnostic(proposal, context, catalog())
    assert not accepted and rejected
    proposal['recommendations'][0]['evidence_ids']=['actual-evidence']
    proposal['recommendations'][0]['expected_discriminator']='Compare clean and biased LLR variation.'
    accepted, rejected = validate_diagnostic(proposal, context, catalog())
    assert not accepted and rejected


def test_failed_live_diagnostic_preserves_attempt_metadata(monkeypatch):
    import nr_ai_qa.ldpc.diagnostics as module
    from nr_ai_qa.ai.llm_client import LlmError
    class FailedClient:
        def __init__(self, *args, **kwargs):
            self.calls = []
        def request(self, *args, **kwargs):
            self.calls.append({'mode': 'live', 'request_sha256': 'a' * 64})
            raise LlmError('fixture')
    monkeypatch.setattr(module, 'LlmClient', FailedClient)
    result = module.advise_diagnostic('evidence', 'live')
    assert len(result['calls']) == 1
    assert result['calls'][0]['request_sha256'] == 'a' * 64
