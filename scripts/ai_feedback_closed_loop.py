"""Evaluate recorded GPU observations with the existing Live client, without scheduling GPU work."""
import argparse
from contextlib import redirect_stdout
import hashlib
import io
import json
import os
from pathlib import Path
import sqlite3
from typing import Literal
from uuid import uuid4

from pydantic import Field
from nr_ai_qa.ai.schemas import StrictModel
from nr_ai_qa.ai.llm_client import LlmClient, LlmError
from nr_ai_qa.qa.runner import read_yaml

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / 'reports/final_investigation/private'
DOCS = ROOT / 'docs/final_completion'
ALLOWED_HYPOTHESES = {'H-NOISE-LLR-SCALING', 'H-NOISE-NUMERICAL-STABILITY', 'H-NOISE-ORDER-EFFECT'}


class FeedbackAssessment(StrictModel):
    hypothesis_id: Literal['H-NOISE-LLR-SCALING', 'H-NOISE-NUMERICAL-STABILITY', 'H-NOISE-ORDER-EFFECT']
    evidence_ids: list[str] = Field(min_length=1, max_length=3)
    claim_ids: list[Literal['SCALED_RECOVERS_22_42', 'SCALED_FAILS_24', 'REVERSED_PERSISTS', 'ISOLATED_PERSISTS']] = Field(min_length=1, max_length=4)
    interpretation: Literal['POSSIBLE_IN_SCOPE', 'INCONCLUSIVE']


class FeedbackOnlyResponse(StrictModel):
    assessments: list[FeedbackAssessment] = Field(min_length=1, max_length=3)
    additional_gpu_request: Literal['NONE']


def validate_feedback(raw, allowed_evidence):
    parsed = FeedbackOnlyResponse.model_validate(raw)
    seen = set()
    for item in parsed.assessments:
        if item.hypothesis_id in seen: raise ValueError('duplicate hypothesis')
        seen.add(item.hypothesis_id)
        if not set(item.evidence_ids) <= allowed_evidence: raise ValueError('unknown evidence')
        claims = set(item.claim_ids)
        if len(claims) != len(item.claim_ids): raise ValueError('duplicate claim')
        if item.hypothesis_id == 'H-NOISE-ORDER-EFFECT':
            if claims != {'REVERSED_PERSISTS', 'ISOLATED_PERSISTS'} or item.interpretation != 'INCONCLUSIVE':
                raise ValueError('order causation is not established by these controls')
            required_evidence = {'E-ORDER', 'E-PROCESS'}
        else:
            if claims != {'SCALED_RECOVERS_22_42', 'SCALED_FAILS_24'}:
                raise ValueError('mixed scaling outcomes must both be represented')
            required_evidence = {'E-LLR-REPLAY'}
        if not required_evidence <= set(item.evidence_ids): raise ValueError('claim evidence missing')
    return parsed.model_dump(mode='json')


def make_scoped_updates(observed):
    if set(observed) != {22, 24, 42} or any(set(x) != {'clean', 'biased', 'scaled_clean'} for x in observed.values()):
        raise ValueError('Unexpected evidence scope')
    return {'scope': 'THREE_SELECTED_SAMPLES_NOT_POPULATION',
            'scaled_clean_recovers': sorted(i for i, x in observed.items() if x['scaled_clean'] == 0),
            'scaled_clean_not_recovered': sorted(i for i, x in observed.items() if x['scaled_clean'] != 0),
            'root_cause': 'INCONCLUSIVE', 'population_conclusion': 'NOT_ASSESSED',
            'decision_authority': 'DETERMINISTIC_EVIDENCE_ONLY'}


def reserve_live_call(path):
    previous = json.loads((ROOT / 'docs/final_ui/live_ai_call_status.json').read_text())
    cap, prior = previous['authorized_calls'], previous['calls_used_this_turn']
    with sqlite3.connect(path, timeout=10) as db:
        db.execute('BEGIN IMMEDIATE')
        used = db.execute('SELECT count(*) FROM calls').fetchone()[0]
        if prior + used >= cap: raise ValueError('LIVE_API_AUTHORIZATION_EXHAUSTED')
        cid = uuid4().hex
        db.execute('INSERT INTO calls(id,status) VALUES (?,?)', (cid, 'RESERVED'))
    return cid, cap - prior - used - 1


def verified_context():
    # Reuse the existing independent requalification scripts before asking AI.
    from scripts.qualify_pusch_order_diagnostic import main as recheck_order
    from scripts.qualify_pusch_llr_replay import main as recheck_llr
    with redirect_stdout(io.StringIO()):
        recheck_order(); recheck_llr()
    order_path = DOCS / 'pusch_noise_order_controls.json'
    process_path = DOCS / 'pusch_noise_process_controls.json'
    replay_path = DOCS / 'pusch_noise_llr_replay.json'
    order, process, replay = [json.loads(p.read_text()) for p in (order_path, process_path, replay_path)]
    evidence = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in
                [('E-ORDER', order_path), ('E-PROCESS', process_path), ('E-LLR-REPLAY', replay_path)]}
    observations = {}
    for row in replay['records']:
        observations.setdefault(row['index'], {})[row['mode']] = row['payload_bit_errors']
    updates = make_scoped_updates(observations)
    if updates['scaled_clean_recovers'] != [22, 42] or updates['scaled_clean_not_recovered'] != [24]:
        raise ValueError('Registered scaling claims no longer match rechecked observations')
    reversed_rows = {x['index']: [o['measurement']['bit_errors'] for o in x['observations']] for x in order['records']}
    isolated_rows = {(x['index'], x['mode']): x['observations'][0]['measurement']['bit_errors'] for x in process['records']}
    if reversed_rows != {22: [0, 3, 0], 24: [0, 2, 0], 42: [0, 2, 0]} or any(
        isolated_rows.get((i, 'biased_only')) != 0 or isolated_rows.get((i, 'clean_only')) != n
        for i, n in [(22, 3), (24, 2), (42, 2)]):
        raise ValueError('Registered order/process claims no longer match rechecked observations')
    context = {'task': 'FEEDBACK_ONLY_ON_COMPLETED_EXPERIMENTS',
               'scope': 'Three selected paired samples; no population or product-defect conclusion.',
               'allowed_evidence_ids': list(evidence), 'evidence_sha256': evidence,
               'claim_definitions': {'SCALED_RECOVERS_22_42': 'Scaled clean LLR recovered samples 22 and 42.',
                                     'SCALED_FAILS_24': 'Scaled clean LLR still had 3 errors for sample 24.',
                                     'REVERSED_PERSISTS': 'Biased-first order retained the clean-fail/biased-pass pattern in all 3.',
                                     'ISOLATED_PERSISTS': 'Separate clean-only and biased-only processes retained that pattern in all 3.'},
               'observations': {'order': [{'index': x['index'], 'errors': [o['measurement']['bit_errors'] for o in x['observations']]} for x in order['records']],
                                'isolated': [{'index': x['index'], 'mode': x['mode'], 'errors': x['observations'][0]['measurement']['bit_errors']} for x in process['records']],
                                'llr_replay': [{'index': x['index'], 'mode': x['mode'], 'errors': x['payload_bit_errors']} for x in replay['records']]},
               'instructions': ['Assess only supplied observations; cite supplied evidence IDs.',
                                'Do not recommend or request new GPU execution.',
                                'For LLR scaling cite E-LLR-REPLAY and both SCALED claims; interpretation can be POSSIBLE_IN_SCOPE or INCONCLUSIVE.',
                                'For order effect cite E-ORDER and E-PROCESS and both PERSISTS claims; interpretation must be INCONCLUSIVE.',
                                'Do not claim product defect, a population effect or a confirmed root cause.',
                                'Use only the given claim IDs; no free-form text, commands, or new GPU requests.']}
    return context, updates


def main():
    parser = argparse.ArgumentParser(); parser.add_argument('--max-attempts', type=int, default=3)
    args = parser.parse_args()
    if not 1 <= args.max_attempts <= 9: raise ValueError('Invalid bounded attempt count')
    context, updates = verified_context()
    key = Path(os.environ.get('NRQA_API_KEY_FILE', str(Path.home() / '.nr-ai-qa-dashscope-key')))
    if not key.is_file() or key.stat().st_mode & 0o077: raise ValueError('CREDENTIAL_UNAVAILABLE_OR_INSECURE')
    os.environ['DASHSCOPE_API_KEY'] = key.read_text().strip()
    os.environ['LLM_MODEL'] = 'qwen3.8-flash'; os.environ['LLM_BASE_URL'] = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
    cfg = read_yaml(ROOT / 'configs/ai_config.yaml')['llm'] | {'max_retries': 0, 'max_completion_tokens': 1200}
    attempts = []; accepted = None
    try:
        for _ in range(args.max_attempts):
            call_id, remaining = reserve_live_call(PRIVATE / 'live_call_ledger.sqlite')
            client = LlmClient('live', cfg, 'nrqa-feedback-only-v1'); response = None; reason = ''
            try:
                response = client.request('triage', 'pusch', context, FeedbackOnlyResponse)
                accepted = validate_feedback(response, set(context['allowed_evidence_ids']))
                client.validated(True, accepted)
                status = 'VALIDATED_FEEDBACK_ONLY'
            except (LlmError, ValueError, TypeError) as exc:
                if client.calls: client.validated(False)
                status = 'REJECTED'; reason = type(exc).__name__ + ': ' + str(exc)[:160]
            private = PRIVATE / (call_id + '.json')
            private.write_text(json.dumps({'context': context, 'response': response, 'calls': client.calls,
                                           'status': status, 'reason': reason}, ensure_ascii=False, indent=2) + '\n')
            os.chmod(private, 0o600)
            with sqlite3.connect(PRIVATE / 'live_call_ledger.sqlite') as db:
                db.execute('UPDATE calls SET status=? WHERE id=?', ('RECORDED', call_id))
            attempts.append({'call_id': call_id, 'status': status, 'reason': reason.split(':', 1)[0],
                             'calls': client.calls, 'raw_response': 'PRIVATE'})
            if accepted is not None: break
            context['instructions'].append('Previous output was rejected. Return the exact schema, cite the required evidence for each claim and include both observations for each hypothesis.')
    finally:
        os.environ.pop('DASHSCOPE_API_KEY', None)
    result = {'status': 'LIVE_FEEDBACK_VALIDATED' if accepted else 'LIVE_FEEDBACK_BLOCKED',
              'mode': 'LIVE', 'model': 'qwen3.8-flash', 'attempts': attempts,
              'accepted_feedback': accepted, 'deterministic_updates': updates,
              'evidence_sha256': context['evidence_sha256'], 'gpu_scheduled': False,
              'remaining_authorized_calls': remaining,
              'scope': 'Feedback on existing evidence; no automatic GPU execution, product verdict or population claim.'}
    (DOCS / 'live_feedback_closed_loop_v2.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'attempts': len(attempts), 'remaining_authorized_calls': remaining,
                      'gpu_scheduled': False, 'assessments': len(accepted['assessments']) if accepted else 0}))


if __name__ == '__main__': main()
