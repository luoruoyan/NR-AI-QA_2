"""Evidence-backed presentation models; no new execution or qualification."""


def ai_followup_groups(data, scenario):
    final = data.get('final_investigation', {})
    groups = {'validation': [], 'blocked': [], 'executed': []}
    calls = [('live_advice', 'PUSCH'), ('live_redesign_record', 'PUSCH'),
             ('live_feedback', 'PUSCH'), ('live_reversal_feedback', 'PUSCH'),
             ('live_bg_feedback', 'LDPC')]
    for key, suite in calls:
        if scenario not in ('BOTH', suite):
            continue
        rec = final.get(key, {})
        if str(rec.get('mode', '')).lower() != 'live':
            continue
        supplemental = rec.get('supplemental_validation', {})
        groups['validation'].append({'scenario': suite, 'mode': 'LIVE', 'call_id': rec.get('call_id'),
            'proposals': rec.get('accepted', []), 'rejected': rec.get('rejected', []),
            'supplemental_validation': supplemental, 'execution': rec.get('execution', 'NOT_RECORDED'),
            'calls': rec.get('calls', []), 'response_sha256': rec.get('response_sha256'),
            'source_run_id': rec.get('source_run_id', 'NOT_RECORDED')})
    if scenario in ('BOTH', 'PUSCH'):
        for revision in final.get('feedback_revisions', []):
            attempts = revision.get('attempts') or [revision]
            for attempt in attempts:
                if not attempt.get('call_id'):
                    continue
                groups['validation'].append({'scenario': 'PUSCH', 'mode': 'LIVE',
                    'call_id': attempt['call_id'], 'proposals': [], 'calls': attempt.get('calls', []),
                    'execution': 'NOT_EXECUTED', 'rejected': attempt.get('rejected', []),
                    'supplemental_validation': {'status': attempt.get('supplemental_review', revision.get('status', 'NOT_RECORDED')),
                                                'reason': attempt.get('reason', revision.get('fact_review', {}))}})
    fb = final.get('live_feedback_call', {})
    if scenario in ('BOTH', 'PUSCH') and fb.get('mode') == 'LIVE':
        groups['validation'].append({'scenario': 'PUSCH', 'mode': 'LIVE',
            'call_id': next(iter(fb.get('attempts', [])), {}).get('call_id'),
            'proposals': [], 'calls': next(iter(fb.get('attempts', [])), {}).get('calls', []),
            'execution': 'FEEDBACK_ONLY_NO_GPU_SCHEDULED', 'feedback': fb.get('accepted_feedback', {}),
            'prior_rejections': final.get('live_feedback_cycle', {}).get('prior_rejections', 'NOT_RECORDED')})
    for entry in final.get('followup', {}).get('BLOCKED_INVESTIGATIONS', []):
        identity = entry.get('investigation_id', '')
        # Prefixes are registry identifiers, not inferred links to execution records.
        suite = 'LDPC' if identity.startswith('BG-') else 'PUSCH' if identity.startswith('NOISE-') else None
        if scenario == 'BOTH' or scenario == suite:
            groups['blocked'].append(dict(entry))
    noise = final.get('live_gpu_noise_result', {})
    if scenario in ('BOTH', 'PUSCH') and noise.get('actual_gpu_execution') is True:
        groups['executed'].append({'run_id': noise['run_id'], 'scenario': 'PUSCH',
            'case_id': noise.get('case_id'), 'status': noise.get('status'),
            'evidence_sha256': noise.get('evidence_sha256'), 'plan_sha256': noise.get('plan_sha256'),
            'core_runtime_qualification': noise.get('core_runtime_qualification', 'NOT_RECORDED'),
            'relationship': '已登记的替代受控实验；原建议的诊断入口仍分别记录。'})
    if scenario in ('BOTH', 'PUSCH'):
        historical = {row.get('case_id'): row for row in data.get('scenarios', {}).get('PUSCH', {}).get('historical_cases', [])}
        for decision in data.get('ai', {}).get('pusch_advice', []):
            case = historical.get(decision.get('candidate_id'))
            if (case and decision.get('validation') == 'ACCEPTED' and decision.get('gpu_executed') is True
                    and case.get('execution_source') == 'REAL_GPU'):
                groups['executed'].append({'run_id': case.get('run_id', 'NOT_RECORDED'), 'scenario': 'PUSCH',
                    'case_id': case['case_id'], 'status': case.get('status', 'NOT_RECORDED'),
                    'evidence_sha256': case.get('evidence_sha256'), 'plan_sha256': 'NOT_RECORDED',
                    'core_runtime_qualification': case.get('evidence_status', 'NOT_RECORDED'),
                    'relationship': '历史 Live 建议候选与真实 GPU 案例通过 Case ID 关联；不证明 AI 改变了测试计划或参数，也不升级当前源码资格。'})
    bg = final.get('bg_current_component', {})
    if scenario in ('BOTH', 'LDPC') and bg.get('execution_source') == 'REAL_GPU':
        groups['executed'].append({'run_id': bg['run_id'], 'scenario': 'LDPC',
            'case_id': 'BG component boundary / single decoder control', 'status': bg.get('qualification'),
            'evidence_sha256': bg.get('worker_result_sha256'), 'plan_sha256': bg.get('plan_sha256'),
            'core_runtime_qualification': bg.get('core_runtime_qualification', 'NOT_RECORDED'),
            'relationship': '已登记的组件替代实验；原建议要求的完整 parity 检查仍未执行。'})
    return groups


def bg_scan_rows(data):
    bg = data.get('final_investigation', {}).get('bg_current_component', {})
    evidence = {k: bg.get(k, 'NOT_RECORDED') for k in ('run_id', 'plan_sha256', 'source_sha256',
        'arrays_sha256', 'worker_result_sha256', 'execution_sha256', 'qualification', 'core_runtime_qualification')}
    return bg.get('boundary_records', []), evidence


def noise_events(data):
    final = data.get('final_investigation', {})
    full = final.get('noise_timeline_evidence', {})
    events = []
    def add(run_id, title, records, **extra):
        if not run_id:
            return
        events.append({'run_id': run_id, 'title': title, 'records': records,
                       'time_precision': 'RUN_ID_DATE_ONLY', **extra})
    if final.get('noise_reversals'):
        add('v23-20261127', '历史 64 对统计与三个反向样本', final['noise_reversals'],
            evidence=final.get('noise_statistics', {}))
    x = final.get('live_gpu_noise_result', {})
    if x.get('actual_gpu_execution') is True:
        add(x.get('run_id'), '20 dB 条件下的受控故障对照', x.get('frames', []), evidence=x)
    x = final.get('reversal_reproduction', {})
    if x.get('execution_source') == 'REAL_GPU':
        add(x.get('run_id'), '三个样本的原顺序复现', x.get('records', []), evidence=x)
    order, process = full.get('order', {}), full.get('process', {})
    if order.get('execution_source') == 'REAL_GPU' and process.get('run_id') == order.get('run_id'):
        add(order.get('run_id'), '顺序反转与独立进程对照', order.get('records', []) + process.get('records', []),
            evidence={'order': order, 'process': process}, core_runtime_qualification='NOT_ASSESSED')
    x = full.get('llr_replay', {})
    if x.get('source') == 'REAL_GPU':
        add(x.get('run_id'), '保存的 LLR 及近似缩放回放', x.get('records', []),
            evidence=x, core_runtime_qualification='NOT_ASSESSED')
    return events
