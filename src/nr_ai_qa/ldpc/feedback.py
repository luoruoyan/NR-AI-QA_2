"""Evidence-bounded risk suggestions and LDPC diagnostic decisions."""
import hashlib
import json
import re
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
    risk_id: str = Field(default='', max_length=80)
    evidence_ids: list[str] = Field(default_factory=list, max_length=8)
    affected_parameters: list[str] = Field(default_factory=list, max_length=12)
    proposed_test_template: str = Field(default='', max_length=128)
    expected_information_gain: str = Field(default='', max_length=300)
    estimated_cost: str = Field(default='', max_length=150)


class RiskResponse(StrictModel):
    model_sha256: str
    recommendations: list[RiskRecommendation] = Field(max_length=6)


def compact_live_candidates(candidates, gap_ids, limit=12):
    if type(limit) is not int or limit < 1:
        raise ValueError('Invalid shortlist limit')
    gaps = set(gap_ids)
    return sorted(candidates, key=lambda c: (
        -len(gaps & set(c.get('coverage_obligations', []))),
        0 if c['candidate_id'] in {'BG-R067', 'BG-R067-ABOVE', 'GENERATED-GOLD-QPSK-RV0'} else 1,
        c['candidate_id']))[:limit]


def verified_historical_evidence(snapshot, root=ROOT):
    """Bind the replay's anomaly references to the saved aggregate and GPU records."""
    root = Path(root).resolve()
    run_id = snapshot.get('run_id')
    if not isinstance(run_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', run_id):
        raise ValueError('Invalid historical run')
    folder = (root / 'reports/ldpc_v1' / run_id).resolve()
    if not folder.is_relative_to(root / 'reports/ldpc_v1'):
        raise ValueError('Historical run path invalid')
    hashes = json.loads((folder / 'run_artifact_hashes.json').read_text())
    result_path = folder / 'gpu_results.json'
    if hashlib.sha256(result_path.read_bytes()).hexdigest() != hashes.get('gpu_results.json'):
        raise ValueError('Aggregate GPU records changed')
    rows = json.loads(result_path.read_text())
    by_id = {row.get('evidence_id'): row for row in rows}
    evidence_ids = {eid for anomaly in snapshot.get('investigation', {}).get('anomalies', [])
                    for eid in anomaly.get('evidence_ids', [])}
    if not evidence_ids:
        raise ValueError('Historical anomalies lack evidence')
    for eid in evidence_ids:
        path = (root / eid).resolve()
        row = by_id.get(eid) or {}
        if (not path.is_relative_to(root / 'reports/ldpc_v1') or not path.is_file() or
                row.get('record_valid') is not True or
                row.get('result', {}).get('actual_result', {}).get('gpu_execution_started') is not True or
                hashlib.sha256(path.read_bytes()).hexdigest() != row.get('evidence_sha256') or
                json.loads(path.read_text()) != row.get('result')):
            raise ValueError('Historical anomaly evidence mismatch')
    return sorted(evidence_ids)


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
            if context.get('require_evidence'):
                if (not row.evidence_ids or not set(row.evidence_ids) <= set(context.get('allowed_evidence_ids', [])) or
                    not row.risk_id.strip() or not row.affected_parameters or
                    row.proposed_test_template != row.candidate_id or
                    not row.expected_information_gain.strip() or not row.estimated_cost.strip()):
                    return False, 'EVIDENCE_OR_DISCRIMINATOR_INVALID'
            ids.add(row.candidate_id)
        return True, None
    except (ValueError, TypeError):
        return False, 'RESPONSE_SCHEMA_INVALID'


def qualify_risk_recommendations(raw, context):
    """Check each schema-valid suggestion independently against the same protected rules."""
    try:
        response = RiskResponse.model_validate(raw)
    except (ValueError, TypeError):
        return [], [{'candidate_id': None, 'reason': 'RESPONSE_SCHEMA_INVALID'}]
    if response.model_sha256 != context['model_sha256']:
        return [], [{'candidate_id': None, 'reason': 'MODEL_HASH_MISMATCH'}]
    if len(response.recommendations) > context['budget']['max_recommendations']:
        return [], [{'candidate_id': None, 'reason': 'BUDGET_EXCEEDED'}]
    accepted, rejected, seen = [], [], set()
    for recommendation in response.recommendations:
        row = recommendation.model_dump()
        valid, reason = validate_risk({'model_sha256': response.model_sha256, 'recommendations': [row]}, context)
        if row['candidate_id'] in seen:
            valid, reason = False, 'DUPLICATE_CANDIDATE'
        seen.add(row['candidate_id'])
        if valid:
            accepted.append(row)
        else:
            rejected.append({'candidate_id': row['candidate_id'], 'reason': reason})
    return accepted, rejected


def advise(bundle, mode, replay=None, *, max_proposals=3, max_llm_calls=1):
    context = {'task': 'LDPC_RISK_RANKING', 'model_sha256': digest(bundle['model']),
               'candidates': [{k: c[k] for k in ('candidate_id', 'requirement_ids', 'coverage_obligations',
                                                  'expected_oracles', 'estimated_cost')} for c in bundle['candidates']],
               'constraints': 'Choose only registered candidates. Do not modify input, oracle, budget or verdict.',
               'budget': {'max_recommendations': min(max_proposals, 6)}}
    if mode != 'mock' and max_llm_calls < 1:
        return {'mode': {'replay': 'RECORDED_REPLAY', 'live': 'LIVE'}.get(mode, mode),
                'prompt_version': 'ldpc-risk-v1', 'context': context, 'live_calls': 0, 'calls': [],
                'priority_ids': [], 'response': None, 'status': 'BUDGET_EXHAUSTED'}
    if mode == 'live':
        # The replay snapshot is integrity checked; linked evidence must also exist locally.
        from nr_ai_qa.dashboard.ldpc import load_ldpc
        try:
            historical = load_ldpc()
            anomalies = historical.get('investigation', {}).get('anomalies', [])
            evidence = verified_historical_evidence(historical)
            context.update(historical_run=historical.get('run_id'),
                           historical_coverage=historical.get('coverage'),
                           uncovered_obligations=historical.get('gaps'),
                           requirements=historical.get('requirements'),
                           observed_anomalies=anomalies,
                           allowed_evidence_ids=sorted(set(evidence)),
                           require_evidence=True,
                           sdk_scope='Pinned SDK, single-component LDPC; no unregistered commands')
            gap_ids = [x['obligation_id'] for x in historical.get('gaps', []) if 'obligation_id' in x]
            context['candidate_pool_total'] = len(context['candidates'])
            context['candidates'] = compact_live_candidates(context['candidates'], gap_ids)
            context['shortlist_basis'] = 'Declared historical gaps first, then registered BG/RV controls; deterministic local shortlist.'
            context['constraints'] += (' proposed_test_template must be exactly the selected candidate_id, '
                                       'not a descriptive sentence. Every recommendation must cite one or more '
                                       'allowed_evidence_ids, give a short risk_id, identify affected parameters, '
                                       'and state information gain. estimated_cost must be a nonempty string; '
                                       'copy or describe the candidate estimated_cost, never leave it empty. '
                                       'Only a real GPU result can '
                                       'qualify coverage; RV recovery is not guaranteed.')
            candidate_details = {c['candidate_id']: c for c in bundle['candidates']}
            for item in context['candidates']:
                full = candidate_details[item['candidate_id']]
                item.update(input_parameters=full['input_parameters'],
                            derived_parameters=full.get('derived_parameters', {}),
                            legality_status=full['legality_status'])
            if not context['allowed_evidence_ids']:
                raise ValueError('No registered historical evidence available')
        except (OSError, ValueError, TypeError):
            return {'mode': 'LIVE', 'prompt_version': 'ldpc-risk-v1', 'context': context,
                    'live_calls': 0, 'calls': [], 'priority_ids': [], 'response': None,
                    'status': 'LIVE_BLOCKED_EVIDENCE', 'error': 'Historical evidence unavailable or invalid'}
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
            if mode == 'live':
                cfg['max_completion_tokens'] = 2400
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
    if mode == 'live':
        accepted, rejected = qualify_risk_recommendations(response, context)
        valid = bool(accepted)
        reason = rejected[0]['reason'] if rejected else None
        output.update(accepted_recommendations=accepted, rejected_recommendations=rejected)
    else:
        valid, reason = validate_risk(response, context)
        accepted = response.get('recommendations', []) if valid else []
        if len(response.get('recommendations', [])) > context['budget']['max_recommendations']:
            valid, reason, accepted = False, 'BUDGET_EXCEEDED', []
    if mode != 'mock':
        curated = {'model_sha256': response['model_sha256'], 'recommendations': accepted} if valid else None
        client.validated(valid, curated)
    output.update(response=response, response_sha256=hashlib.sha256(json.dumps(response, sort_keys=True).encode()).hexdigest(),
                  status=('PARTIALLY_ACCEPTED' if valid and mode == 'live' and rejected else 'ACCEPTED') if valid else 'REJECTED', rejection_reason=reason)
    if valid:
        output['priority_ids'] = [x['candidate_id'] for x in accepted]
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
    out = {'anomalies': [], 'contract_reviews': [], 'hypotheses': [], 'updates': [], 'priority_ids': [], 'decisions': [],
           'regression_candidates': [], 'ai': {'accepted': [], 'mode': kwargs.get('mode', 'deterministic')}}
    if standalone:
        out['contract_reviews'].append({'review_id': 'LDPC-STANDALONE-RV',
            'classification': 'STANDALONE_RECOVERY_NOT_GUARANTEED', 'product_defect_confirmed': False,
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
