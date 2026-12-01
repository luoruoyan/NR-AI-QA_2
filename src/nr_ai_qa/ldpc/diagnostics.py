"""Validate diagnostic advice against the existing investigation catalog."""
from nr_ai_qa.investigation.ai_investigator import InvestigationResponse, validate_response
from nr_ai_qa.investigation.experiments import catalog
from nr_ai_qa.ai.llm_client import LlmClient, LlmError
from nr_ai_qa.qa.runner import ROOT, read_yaml


def validate_diagnostic(raw, context, experiments):
    accepted, rejected = validate_response(raw, context, experiments)
    final = []
    for proposal in accepted:
        text = proposal['expected_discriminator'].lower()
        if proposal['experiment_id'] == 'BG-DECODER' and not ('raw' in text and ('slice' in text or 'wrapper' in text)):
            rejected.append({'experiment_id': proposal['experiment_id'], 'reason': 'NO_BG_SLICE_DISCRIMINATOR'})
        else:
            final.append(proposal)
    return final, rejected


def advise_diagnostic(evidence_id, mode='mock', replay=None):
    experiments = catalog()
    selected = experiments['BG-DECODER']
    context = {'task': 'DIAGNOSTIC_INVESTIGATION', 'allowed_experiment_ids': ['BG-DECODER'],
               'allowed_evidence_ids': [evidence_id], 'experiments': [selected],
               'budget': {'gpu_seconds': 90, 'tb': 1},
               'execution_authorized': False, 'scope': 'component-only; no product-defect decision',
               'instructions': 'Use only the supplied experiment ID, anomaly ID, hypothesis IDs, action and '
                               'oracle IDs. Cite the supplied evidence ID. State a short discriminator comparing '
                               'raw decoder output with wrapper slice, payload and CRC. Keep explanation under '
                               '400 characters. A recommendation is not a verified product defect.'}
    cfg = read_yaml(ROOT / 'configs/ai_config.yaml')['llm']
    cfg['max_retries'] = 0
    if mode == 'live':
        cfg['max_completion_tokens'] = 1800
    client = None
    try:
        client = LlmClient(mode, cfg, 'ldpc-diagnostic-v1', replay=replay)
        raw = client.request('triage', 'ldpc', context, InvestigationResponse)
        accepted, rejected = validate_diagnostic(raw, context, experiments)
        client.validated(bool(accepted), raw if accepted else None)
        return {'mode': mode.upper(), 'context': context, 'response': raw, 'accepted': accepted,
                'rejected': rejected, 'calls': client.calls, 'execution': 'NOT_AUTHORIZED'}
    except (LlmError, OSError, ValueError, TypeError) as exc:
        return {'mode': mode.upper(), 'context': context, 'accepted': [], 'rejected': [{'reason': type(exc).__name__}],
                'calls': client.calls if client else [], 'execution': 'NOT_AUTHORIZED'}
