"""Bounded live PUSCH investigation using the registered client and validator."""
import argparse
import json
import os
import sqlite3
from pathlib import Path
from uuid import uuid4

from nr_ai_qa.ai.llm_client import LlmClient
from nr_ai_qa.investigation.ai_investigator import ask
from nr_ai_qa.investigation.experiments import catalog
from nr_ai_qa.investigation.followup import FollowupStore
from nr_ai_qa.qa.runner import ROOT, read_yaml


def reserve(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with sqlite3.connect(path,timeout=10) as db:
        db.execute('CREATE TABLE IF NOT EXISTS calls (id TEXT PRIMARY KEY, status TEXT NOT NULL)')
        db.execute('BEGIN IMMEDIATE')
        n=db.execute('SELECT count(*) FROM calls').fetchone()[0]
        if n>=8: raise ValueError('LIVE_INVESTIGATION_BUDGET_EXHAUSTED')
        call_id=uuid4().hex
        db.execute('INSERT INTO calls VALUES (?,?)',(call_id,'RESERVED'))
    return call_id


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--redesign-noise-numeric',action='store_true')
    parser.add_argument('--feedback-current',action='store_true')
    parser.add_argument('--feedback-reversals',action='store_true')
    parser.add_argument('--feedback-bg',action='store_true')
    args=parser.parse_args()
    if sum((args.redesign_noise_numeric,args.feedback_current,args.feedback_reversals,args.feedback_bg))>1:raise ValueError('Choose one task')
    root=Path(ROOT); out=root/'reports/final_investigation/private';out.mkdir(parents=True,exist_ok=True,mode=0o700)
    os.chmod(out,0o700)
    prior=json.loads((root/'docs/final_ui/live_ai_call_status.json').read_text())
    if prior['authorized_calls']-prior['calls_used_this_turn']<8:
        raise ValueError('EXISTING_LIVE_AUTHORIZATION_INSUFFICIENT')
    key=Path('/root/.nr-ai-qa-dashscope-key')
    if not key.is_file() or key.stat().st_mode & 0o077: raise ValueError('CREDENTIAL_UNAVAILABLE_OR_INSECURE')
    os.environ['DASHSCOPE_API_KEY']=key.read_text().strip()
    os.environ['LLM_MODEL']='qwen3.8-flash'
    os.environ['LLM_BASE_URL']='https://dashscope.aliyuncs.com/compatible-mode/v1'
    stat=json.loads((root/'docs/final_investigation/pusch_noise_statistics.json').read_text())
    pairs=json.loads((root/'docs/final_investigation/pusch_noise_pairs.json').read_text())
    exps=catalog();evidence='historical:v23-20261127:NOISE-STAT:212befe0ced3fa96f1c59406e7dcf82c7a65543675c63621773a4cb9a64fddb1'
    context={'task':'DIAGNOSTIC_INVESTIGATION','scope':'historical controlled injection; no product defect decision',
        'allowed_evidence_ids':[evidence], 'allowed_experiment_ids':['NOISE-NUMERIC','NOISE-STAT'],
        'experiments':[exps['NOISE-NUMERIC'],exps['NOISE-STAT']], 'budget':{'gpu_seconds':180,'tb':64},
        'observation':{'injection':pairs['injection'],'config':pairs['config'],'statistics':stat['statistics'],
            'reversals':[x for x in pairs['pairs'] if x['outcome']=='FAIL_PASS']},
        'rules':['Recommend at most one registered experiment using only allowed IDs and hypotheses.',
                 'For NOISE-NUMERIC mention clean and LLR in expected_discriminator.',
                 'Explain a measurable discriminator in under 180 characters; explanation under 200 characters.',
                 'Record that the statistical experiment is historical; no new execution is implied.']}
    if args.redesign_noise_numeric:
        context['allowed_experiment_ids']=['NOISE-NUMERIC']
        context['experiments']=[exps['NOISE-NUMERIC']]
        context['rules']+=['Redesign a prior rejected proposal that lacked a measurable discriminator.',
            'Explain how clean and biased LLR differences compare with clean-repeat variation; cite the supplied evidence.',
            'Explicitly distinguish numerical scaling from baseline numerical variation without claiming a product defect.']
    if args.feedback_current:
        observed=json.loads((root/'docs/final_investigation/live_gpu_noise_result.json').read_text())
        updates=json.loads((root/'docs/final_investigation/hypothesis_updates.json').read_text())
        evidence='current:noise-live-redesign-20261203-r1:'+observed['evidence_sha256']
        context['allowed_evidence_ids']=[evidence]
        context['observation']={'scope':observed['scope'],'status':observed['status'],'samples':observed['samples'],
            'detections':observed['detections'],'clean_passes':observed['clean_passes'],'oracle':observed['oracle'],
            'hypothesis_updates':updates['updates'],'core_runtime_qualification':observed['core_runtime_qualification']}
        context['rules']+=['Assess the new GPU observation only in its declared 20 dB controlled scope.',
            'Suggest a registered next experiment and distinguish it from the historical low-SNR reversals.',
            'Core runtime qualification remains unassessed; do not claim product defect or performance equivalence.']
    if args.feedback_reversals:
        observed=json.loads((root/'docs/final_investigation/pusch_reversal_reproduction.json').read_text())
        evidence='current:pusch-reversal-controls-20261203-r2:'+observed['worker_result_sha256']
        context['allowed_evidence_ids']=[evidence]
        context['observation']={'scope':observed['limitations'],'records':observed['records'],
            'qualification':observed['qualification'],'core_runtime_qualification':observed['core_runtime_qualification']}
        context['rules']+=['Three selected historical-IQ-matched samples are not a statistical performance sample.',
            'One clean-repeat has a different bit-error count; distinguish numeric sensitivity from state/order effects.',
            'Do not claim a product defect or exact historical payload identity; propose only registered experiments.']
    if args.feedback_bg:
        observed=json.loads((root/'docs/final_investigation/bg_current_component_results.json').read_text())
        context['scope']='current direct LDPC component evidence only; no scheduled product defect decision'
        evidence='current:bg-component-controls-20261203-r1:'+observed['worker_result_sha256']
        context['allowed_evidence_ids']=[evidence]
        context['allowed_experiment_ids']=['BG-COMPONENT','BG-DECODER']
        context['experiments']=[exps['BG-COMPONENT'],exps['BG-DECODER']]
        context['observation']={'boundary_records':observed['boundary_records'],'decoder':observed['decoder'],
            'qualification':observed['qualification'],'limitations':observed['limitations']}
        context['rules']=['Choose at most one registered BG experiment and only supplied IDs.',
            'Keep expected_discriminator under 180 characters and explanation under 200 characters.',
            'The current scan checks geometry not the full parity matrix; the decoder sample is unscheduled.',
            'Do not claim a confirmed product defect or established scheduled PUSCH impact.']
    cfg=read_yaml(root/'configs/ai_config.yaml')['llm']|{'max_retries':0,'max_completion_tokens':1800}
    call_id=reserve(out/'live_call_ledger.sqlite')
    client=LlmClient('live',cfg,'nrqa-final-investigation-v1')
    try:
        store=FollowupStore(out/'followup.sqlite')
        if args.feedback_bg:
            from nr_ai_qa.ai.llm_client import LlmError
            from nr_ai_qa.investigation.ai_investigator import InvestigationResponse,validate_response
            import hashlib
            response=None
            try:
                response=client.request('triage','ldpc',context,InvestigationResponse)
                accepted,rejected=validate_response(response,context,exps)
                client.validated(bool(accepted),response if accepted else None)
                result={'mode':'live','response':response,'accepted':accepted,'rejected':rejected,
                        'response_sha256':hashlib.sha256(json.dumps(response,sort_keys=True,ensure_ascii=False).encode()).hexdigest(),'calls':client.calls}
            except (LlmError,ValueError,TypeError) as exc:
                if client.calls:client.validated(False)
                result={'mode':'live','response':response,'accepted':[],'rejected':[{'reason':type(exc).__name__}],
                        'response_sha256':None,'calls':client.calls}
            for index,item in enumerate(result['accepted']):
                store.record(f'BG-R067:{call_id}:accepted-{index}','LDPC',call_id,1,'PROPOSAL_ACCEPTED',next_action='Check registered follow-up availability and budget')
            for index,item in enumerate(result['rejected']):
                store.record(f'BG-R067:{call_id}:rejected-{index}','LDPC',call_id,1,'PROPOSAL_REJECTED_DISCRIMINATION',reason=item.get('reason','UNKNOWN'),next_action='Review and redesign before execution')
        else:
            result=ask(client,context,exps,followup_store=store,
                       investigation_id='NOISE-VARIANCE',proposal_id=call_id)
        temporary=out/(call_id+'.tmp'); final=out/(call_id+'.json')
        temporary.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n');os.chmod(temporary,0o600);temporary.replace(final)
        with sqlite3.connect(out/'live_call_ledger.sqlite') as db:
            db.execute('UPDATE calls SET status=? WHERE id=?',('RECORDED',call_id))
        public={k:result.get(k) for k in ('mode','accepted','rejected','response_sha256','calls')}
        for item in public.get('rejected',[]): item.pop('detail',None)
        source_run=('bg-component-controls-20261203-r1' if args.feedback_bg else
                    'pusch-reversal-controls-20261203-r2' if args.feedback_reversals else
                    'noise-live-redesign-20261203-r1' if args.feedback_current else 'v23-20261127')
        public.update({'call_id':call_id,'source_run_id':source_run,'execution':'NOT_EXECUTED','raw_response':'PRIVATE'})
        name=('live_noise_redesign.json' if args.redesign_noise_numeric else
              'live_bg_feedback.json' if args.feedback_bg else
              'live_reversal_feedback.json' if args.feedback_reversals else
              'live_noise_feedback.json' if args.feedback_current else 'live_noise_advice.json')
        (root/'docs/final_investigation'/name).write_text(json.dumps(public,ensure_ascii=False,indent=2)+'\n')
        if args.redesign_noise_numeric:
            prior_id='NOISE-VARIANCE:prior-discriminator'
            revision=len(store.revisions(prior_id))+1
            if result['accepted']:
                store.record(prior_id,'PUSCH','prior-discriminator',revision,'PROPOSAL_ACCEPTED',
                    next_action='Check diagnostic availability and freeze plan before any GPU execution')
                store.advance(prior_id,'EXPERIMENT_BLOCKED',reason='DIAGNOSTIC_UNAVAILABLE',
                    next_action='Review a supported registered execution path; historical evidence is not a new run',evidence=[])
            else:
                reason=result['rejected'][0]['reason'] if result['rejected'] else 'NO_RECOMMENDATION'
                store.record(prior_id,'PUSCH','prior-discriminator',revision,'PROPOSAL_REJECTED_DISCRIMINATION',
                    reason=reason,next_action='Review redesigned proposal and obtain a discriminating experiment')
        print(json.dumps({'call_id':call_id,'accepted':len(result['accepted']),'rejected':len(result['rejected']),
                          'request_recorded':bool(result['calls'])}))
    finally:
        os.environ.pop('DASHSCOPE_API_KEY',None)


if __name__=='__main__': main()
