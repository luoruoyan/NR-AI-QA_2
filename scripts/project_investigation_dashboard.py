"""Add verified historical investigation summaries to the offline replay."""
import hashlib
import json
from pathlib import Path

from nr_ai_qa.dashboard.final_registry import validate_registry
from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.provenance import digest

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'docs/final_investigation'
REPLAY=ROOT/'data/replay/final_release'


def read(name):return json.loads((OUT/name).read_text())


def main():
    data=json.loads((REPLAY/'snapshot.json').read_text())
    frozen=json.loads((ROOT/'reports/coverage_v2/pusch-full-coverage-20261203-final/source_manifest.json').read_text())
    current=source_manifest();old={x['relative_path']:x['sha256'] for x in frozen['files']};new={x['relative_path']:x['sha256'] for x in current['files']}
    data['sources']['gpu_execution_source_sha256']=digest(frozen)
    data['sources']['current_project_source_sha256']=digest(current)
    data['sources']['files_changed_since_gpu_execution']=sorted(k for k in old.keys()|new.keys() if old.get(k)!=new.get(k))
    for record in data['scenarios'].values():record['current_source_qualification']='GPU_REQUALIFICATION_REQUIRED'
    pairs=read('pusch_noise_pairs.json')
    redesign=read('live_noise_redesign.json')
    gpu_result=read('live_gpu_noise_result.json') if (OUT/'live_gpu_noise_result.json').exists() else None
    reversal=read('pusch_reversal_reproduction.json') if (OUT/'pusch_reversal_reproduction.json').exists() else None
    reversals=[x.copy() for x in pairs['pairs'] if x['outcome']=='FAIL_PASS']
    if reversal and reversal.get('qualification')=='SCOPED_ARRAY_AND_OBSERVATION_RECHECKED':
        measured={r['index']:r for r in reversal['records']}
        for item in reversals:
            row=measured.get(item['index'])
            if row:
                item.update({'reproduction_run_id':reversal['run_id'],'historical_iq_match':row['historical_iq_match'],
                    'reproduced_clean_errors':row['observations']['clean']['bit_errors'],
                    'reproduced_biased_errors':row['observations']['biased']['bit_errors'],
                    'clean_repeat_errors':row['observations']['repeat']['bit_errors'],
                    'reproduced_llr_sign_flips':row['llr_sign_flip_count']})
    data['final_investigation']={'bg_boundary':read('bg_boundary_scan.json'),'bg_decoder':read('bg_decoder_wrapper_results.json'),
        'noise_statistics':read('pusch_noise_statistics.json'),
        'noise_reversals':reversals,'reversal_reproduction':reversal,
        'noise_config':pairs['config'],'noise_injection':pairs['injection'],'noise_pairing_status':pairs['pairing_status'],
        'followup':read('ai_investigation_queue.json'),'live_advice':read('live_noise_advice.json'),
        'live_redesign':({'accepted':[],'display_status':'ALTERNATIVE_EXECUTED_SEE_FOLLOWUP'} if gpu_result else redesign),
        'live_redesign_record':redesign,'live_gpu_noise_result':gpu_result,
        'live_feedback':read('live_noise_feedback.json') if (OUT/'live_noise_feedback.json').exists() else None,
        'live_reversal_feedback':read('live_reversal_feedback.json') if (OUT/'live_reversal_feedback.json').exists() else None,
        'bg_current_component':read('bg_current_component_results.json') if (OUT/'bg_current_component_results.json').exists() else None,
        'live_bg_feedback':read('live_bg_feedback.json') if (OUT/'live_bg_feedback.json').exists() else None,
        'scope':'HISTORICAL_VERIFIED_WITH_SEPARATE_CURRENT_GPU_DIAGNOSTIC' if gpu_result else 'HISTORICAL_VERIFIED_AND_LIVE_ADVICE_NO_NEW_GPU'}
    regression_path=OUT/'full_gpu_regression.json'
    if regression_path.exists():
        reg=read('full_gpu_regression.json')
        if reg.get('executed_nodes')==66:
            data['regression']['pusch_runs']=[r for r in data['regression']['pusch_runs'] if r.get('run_id')!=reg['run_id']]
            data['regression']['pusch_runs'].append({'run_id':reg['run_id'],'scenario':'PUSCH + LDPC pytest',
                'status':'66_PYTEST_NODES_PASSED','pusch_nodes':reg['pusch_nodes'],'ldpc_nodes':reg['ldpc_nodes'],
                'actual_gpu_cases':'NOT_MEASURED','case_evidence_qualification':reg['case_evidence_qualification'],
                'source_sha256':reg['source_sha256'],'plan_sha256':reg['plan_sha256']})
    validate_registry(data)
    raw=(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+'\n').encode()
    (REPLAY/'snapshot.json').write_bytes(raw);(REPLAY/'snapshot.sha256').write_text(hashlib.sha256(raw).hexdigest()+'\n')
    (OUT/'current_source_manifest.json').write_text(json.dumps(current,indent=2)+'\n')
    print(json.dumps({'current_source_sha256':digest(current),'gpu_source_sha256':digest(frozen),'snapshot_sha256':hashlib.sha256(raw).hexdigest()}))


if __name__=='__main__':main()
