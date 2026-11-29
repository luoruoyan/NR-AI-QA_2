"""Evidence-bounded risk suggestions and LDPC diagnostic decisions."""
import hashlib
import json
from pathlib import Path
from typing import Literal

from pydantic import Field
from nr_ai_qa.ai.llm_client import LlmClient, LlmError
from nr_ai_qa.ai.schemas import StrictModel
from nr_ai_qa.qa.runner import ROOT, read_yaml
from nr_ai_qa.regression.provenance import digest


class RiskRecommendation(StrictModel):
    candidate_id: str
    requirement_ids: list[str]
    reason: str = Field(max_length=300)
    priority: Literal['HIGH', 'MEDIUM', 'LOW']


class RiskResponse(StrictModel):
    model_sha256: str
    recommendations: list[RiskRecommendation] = Field(max_length=6)


def validate_risk(raw, context):
    try:
        response = RiskResponse.model_validate(raw)
        candidates = {x['candidate_id']: x for x in context['candidates']}
        if response.model_sha256 != context['model_sha256']:
            return False, 'MODEL_HASH_MISMATCH'
        ids = set()
        for row in response.recommendations:
            candidate = candidates.get(row.candidate_id)
            if not candidate or row.candidate_id in ids or not set(row.requirement_ids) <= set(candidate['requirement_ids']):
                return False, 'CANDIDATE_OR_REQUIREMENT_INVALID'
            if not row.requirement_ids or not row.reason.strip():
                return False, 'REASON_OR_REQUIREMENT_MISSING'
            ids.add(row.candidate_id)
        return True, None
    except (ValueError, TypeError):
        return False, 'RESPONSE_SCHEMA_INVALID'


def advise(bundle, mode, replay=None, *, max_proposals=3, max_llm_calls=1):
    context = {'task': 'LDPC_RISK_RANKING', 'model_sha256': digest(bundle['model']),
               'candidates': [{k: c[k] for k in ('candidate_id', 'requirement_ids', 'coverage_obligations',
                                                  'expected_oracles', 'estimated_cost')} for c in bundle['candidates']],
               'constraints': 'Choose only registered candidates. Do not modify input, oracle, budget or verdict.',
               'budget': {'max_recommendations': min(max_proposals, 6)}}
    output = {'mode': {'mock': 'MOCK', 'replay': 'RECORDED_REPLAY', 'live': 'LIVE'}.get(mode, mode),
              'prompt_version': 'ldpc-risk-v1', 'context': context, 'live_calls': 0, 'calls': [],
              'priority_ids': [], 'response': None, 'status': 'UNAVAILABLE'}
    if mode == 'mock':
        selected = next((c for c in context['candidates'] if c['candidate_id'] == 'GENERATED-GOLD-QPSK-RV1'),
                        next(c for c in context['candidates'] if c['candidate_id'] == 'BG-R067'))
        response = {'model_sha256': context['model_sha256'], 'recommendations': [
            {'candidate_id': selected['candidate_id'], 'requirement_ids': ['R-BG'],
             'priority': 'HIGH', 'reason': 'Exercise a registered short-block risk interaction.'}]}
        output['calls'] = [{'mode': 'mock', 'context_sha256': digest(context)}]
    else:
        if max_llm_calls < 1:
            output['status'] = 'BUDGET_EXHAUSTED'
            return output
        client = None
        try:
            cfg = read_yaml(ROOT / 'configs/ai_config.yaml')['llm']
            cfg['max_retries'] = 0
            client = LlmClient(mode, cfg, output['prompt_version'], replay=Path(replay) if replay else None)
            response = client.request('coverage', 'ldpc', context, RiskResponse)
            output['calls'] = client.calls
            output['live_calls'] = int(mode == 'live' and bool(client.calls))
        except (LlmError, OSError, ValueError) as exc:
            output['calls'] = client.calls if client else []
            output['live_calls'] = len(output['calls']) if mode == 'live' else 0
            output['status'] = 'LIVE_NOT_VERIFIED' if mode == 'live' else 'REPLAY_NOT_VERIFIED'
            output['error'] = str(exc)[:200]
            return output
    valid, reason = validate_risk(response, context)
    if len(response.get('recommendations', [])) > context['budget']['max_recommendations']:
        valid, reason = False, 'BUDGET_EXCEEDED'
    if mode != 'mock':
        client.validated(valid, response if valid else None)
    output.update(response=response, response_sha256=hashlib.sha256(json.dumps(response, sort_keys=True).encode()).hexdigest(),
                  status='ACCEPTED' if valid else 'REJECTED', rejection_reason=reason)
    if valid:
        output['priority_ids'] = [x['candidate_id'] for x in response['recommendations']]
    return output


def investigate(bundle, rows, previously_executed_ids, **kwargs):
    valid = []
    for row in rows:
        result = row.get('result') or {}
        actual = result.get('actual_result') or {}
        if (row.get('record_valid') is True and row.get('evidence_id') and
                row.get('input_sha256') == digest(result.get('test_parameters')) and
                result.get('case_id') == row.get('case_id') and actual.get('gpu_execution_started') is True):
            valid.append(row)
    standalone = [r for r in valid if r['qualification'].get('classification_reason') == 'NONZERO_RV_STANDALONE_RECOVERY_NOT_GUARANTEED']
    observed = next((r for r in valid if r['case_id'] == 'BG-R067'
                     and r['qualification']['status'] == 'KNOWN_COMPONENT_DISCREPANCY'), None)
    out = {'anomalies': [], 'hypotheses': [], 'updates': [], 'priority_ids': [], 'decisions': [],
           'regression_candidates': [], 'ai': {'accepted': [], 'mode': kwargs.get('mode', 'deterministic')}}
    if standalone:
        out['anomalies'].append({'anomaly_id': 'LDPC-STANDALONE-RV',
            'classification': 'NEEDS_HUMAN_REVIEW', 'product_defect_confirmed': False,
            'evidence_ids': [r['evidence_id'] for r in standalone]})
        candidates = {c['candidate_id'] for c in bundle['candidates']}
        if 'GENERATED-GOLD-QPSK-RV0' in candidates and 'GENERATED-GOLD-QPSK-RV0' not in previously_executed_ids:
            out['priority_ids'].append('GENERATED-GOLD-QPSK-RV0')
    if observed is None:
        return out
    control = next((r for r in valid if r['case_id'] == 'BG-R067-ABOVE'), None)
    state = 'TESTABLE'
    if control:
        actual = control['result']['actual_result']
        state = 'SUPPORTED' if actual.get('native_bg') == actual.get('sdk_helper_bg') == 1 else 'REFUTED'
    evidence = [observed['evidence_id']] + ([control['evidence_id']] if control else [])
    out['anomalies'].append({'anomaly_id': 'BG-R067', 'classification': 'KNOWN_COMPONENT_DISCREPANCY',
                         'evidence_ids': evidence, 'product_defect_confirmed': False})
    out['hypotheses'] = [{'hypothesis_id': 'H-BG-THRESHOLD', 'status': state,
                          'evidence_ids': evidence, 'scope': 'selected component boundary'}]
    out['updates'] = out['hypotheses']
    if not control and 'BG-R067-ABOVE' not in previously_executed_ids:
        out['priority_ids'].insert(0, 'BG-R067-ABOVE')
    out['regression_candidates'] = [{'regression_id': 'LDPC-BG-BOUNDARY', 'revision': 1,
        'origin_anomaly_id': 'BG-R067', 'source_evidence': evidence,
        'classification': 'KNOWN_COMPONENT_DISCREPANCY', 'review_status': 'PENDING_REVIEW'}]
    if out['priority_ids'] and kwargs.get('mode') == 'mock':
        out['ai']['accepted'] = [{'candidate_id': 'BG-R067-ABOVE', 'source': 'MOCK'}]
    out['decisions'] = ['RECHECK_BOUNDARY' if out['priority_ids'] else 'STOP_NO_NEW_INFORMATION']
    return out
