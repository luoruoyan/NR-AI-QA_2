"""Persist a bounded, evidence-checked feedback cycle into the existing follow-up ledger."""
import hashlib
import json
from contextlib import redirect_stdout
import io
from pathlib import Path

from nr_ai_qa.investigation.followup import FollowupStore
from scripts.ai_feedback_closed_loop import validate_feedback, verified_context

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / 'docs/final_completion'


def build_closeout(feedback):
    if feedback.get('mode') != 'LIVE' or feedback.get('status') != 'LIVE_FEEDBACK_VALIDATED' or feedback.get('gpu_scheduled') is not False:
        raise ValueError('A validated live feedback-only result is required')
    valid = validate_feedback(feedback['accepted_feedback'], set(feedback['evidence_sha256']))
    updates = feedback['deterministic_updates']
    if updates['root_cause'] != 'INCONCLUSIVE' or updates['population_conclusion'] != 'NOT_ASSESSED':
        raise ValueError('Unexpected scientific conclusion')
    return {'feedback_cycle': 'COMPLETE_IN_SCOPE', 'investigation_root_cause': 'INCONCLUSIVE',
            'population_conclusion': 'NOT_ASSESSED', 'gpu_scheduled': False,
            'accepted_feedback': valid, 'deterministic_updates': updates,
            'evidence_sha256': feedback['evidence_sha256'],
            'scope': 'Existing three-sample GPU investigation; no full-regression qualification implied'}


def link_scoped_alternative(store, investigation_id, proposal_id, scenario, run_id):
    revisions = store.revisions(investigation_id)
    if not revisions: raise ValueError('Original follow-up revision missing')
    if revisions[-1]['reason'] != 'SCOPED_ALTERNATIVE_EXECUTED':
        store.record(investigation_id, scenario, proposal_id, len(revisions) + 1, 'OPEN',
                     reason='SCOPED_ALTERNATIVE_EXECUTED',
                     next_action=f'替代运行 {run_id} 已有实际证据；原建议并未标记为执行，适用范围和未覆盖部分仍需区分。')


def main():
    path = DOCS / 'live_feedback_closed_loop_v2.json'
    feedback = json.loads(path.read_text())
    context, actual_updates = verified_context()
    if feedback['evidence_sha256'] != context['evidence_sha256'] or feedback['deterministic_updates'] != actual_updates:
        raise ValueError('Current evidence or deterministic update changed')
    result = build_closeout(feedback)
    result['validated_feedback_sha256'] = hashlib.sha256(path.read_bytes()).hexdigest()
    result['accepted_call_id'] = feedback['attempts'][-1]['call_id']
    result['prior_rejections'] = ['schema length', 'experiment budget', 'unsupported model inference']
    store = FollowupStore(ROOT / 'reports/final_investigation/private/followup.sqlite')
    targets = [
        ('NOISE-COMPLETION:f018ecc468f34f2a8342d55caeee526e:rejected-0', 'f018ecc468f34f2a8342d55caeee526e', 'FEEDBACK_RESULT_VALIDATED'),
        ('NOISE-COMPLETION:d58e1b5456114736a7ebfbafd89a5c00:rejected-0', 'd58e1b5456114736a7ebfbafd89a5c00', 'FEEDBACK_RESULT_VALIDATED'),
        ('NOISE-VARIANCE:5905b7296b2b4f4bb89065444fabe513:accepted-0', '5905b7296b2b4f4bb89065444fabe513', 'FEEDBACK_RESULT_VALIDATED'),
        ('NOISE-VARIANCE:prior-schema', 'prior-schema', 'SUPERSEDED_ORIGINAL_RESPONSE_UNAVAILABLE'),
    ]
    for investigation_id, proposal_id, reason in targets:
        revisions = store.revisions(investigation_id)
        if not revisions: raise ValueError('Original follow-up revision missing')
        if revisions[-1]['reason'] != reason:
            store.record(investigation_id, 'PUSCH', proposal_id, len(revisions) + 1, 'OPEN',
                         reason=reason,
                         next_action=('原历史回复未保存，不能声称原建议已修复或接受；新证据的独立 Live 反馈已校验，根因仍为 INCONCLUSIVE。'
                                      if reason == 'SUPERSEDED_ORIGINAL_RESPONSE_UNAVAILABLE' else
                                      '新 Live 反馈已完成事实与证据校验：顺序因素尚不确定；LLR 尺度可能影响所选样本。确定性复核中 22、42 恢复，24 仍有 3 位错误；未批准新 GPU 实验。'))
    noise = json.loads((ROOT / 'docs/final_investigation/live_gpu_noise_result.json').read_text())
    if noise['status'] != 'EXPECTED_DETECTION' or noise['run_id'] != 'noise-live-redesign-20261203-r1':
        raise ValueError('Noise alternative evidence missing')
    noise_root = ROOT / 'reports/final_investigation/noise-live-redesign-20261203-r1'
    case_path = noise_root / 'case.json'
    evidence = noise_root / 'runner/evidence/PUSCH-NOISE-LIVE-REDESIGN-R1.json'
    arrays = evidence.with_suffix('.npz')
    if hashlib.sha256(evidence.read_bytes()).hexdigest() != noise['evidence_sha256'] or hashlib.sha256(arrays.read_bytes()).hexdigest() != noise['private_array_sha256']:
        raise ValueError('Noise alternative raw evidence changed')
    from nr_ai_qa.regression.case_qualification import qualify_case
    checked = qualify_case(json.loads(evidence.read_text()), json.loads(case_path.read_text()),
                           project=ROOT, evidence_path=evidence, arrays_path=arrays)
    if not checked['qualified'] or not checked['oracle_qualified']:
        raise ValueError('Noise alternative oracle did not qualify')
    from scripts.qualify_bg_component import main as recheck_bg
    with redirect_stdout(io.StringIO()): recheck_bg()
    bg = json.loads((ROOT / 'docs/final_investigation/bg_current_component_results.json').read_text())
    if bg['run_id'] != 'bg-component-controls-20261203-r1' or bg['decoder']['payload_bit_errors'] != 0:
        raise ValueError('BG alternative evidence missing')
    link_scoped_alternative(store, 'NOISE-VARIANCE:prior-discriminator', 'prior-discriminator', 'PUSCH', noise['run_id'])
    link_scoped_alternative(store, 'NOISE-VARIANCE:a355a6c928af4ccc881345252fa00043:accepted-0',
                            'a355a6c928af4ccc881345252fa00043', 'PUSCH', noise['run_id'])
    link_scoped_alternative(store, 'BG-R067:prior-accepted', 'prior-bg', 'LDPC', bg['run_id'])
    names = ['OPEN_INVESTIGATIONS', 'BLOCKED_INVESTIGATIONS', 'UNPROCESSED_REJECTIONS',
             'READY_EXPERIMENTS', 'COMPLETED_DIAGNOSTICS']
    views = {name: store.list(name) for name in names}
    (DOCS / 'ai_followup_ledger.json').write_text(json.dumps(views, ensure_ascii=False, indent=2) + '\n')
    (DOCS / 'live_feedback_closeout.json').write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'feedback_cycle': result['feedback_cycle'], 'root_cause': result['investigation_root_cause'],
                      'accepted_call_id': result['accepted_call_id'], 'gpu_scheduled': False}))


if __name__ == '__main__': main()
