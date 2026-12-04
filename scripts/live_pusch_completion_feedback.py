"""Submit scoped, sanitized new observations to the existing bounded live client."""
import hashlib
import argparse
import json
import os
from pathlib import Path
import sqlite3

from nr_ai_qa.ai.llm_client import LlmClient
from nr_ai_qa.investigation.ai_investigator import ask
from nr_ai_qa.investigation.experiments import catalog
from nr_ai_qa.investigation.followup import FollowupStore
from nr_ai_qa.qa.runner import read_yaml
from scripts.run_final_investigation_live import reserve

ROOT = Path(__file__).resolve().parents[1]
PRIVATE = ROOT / 'reports/final_investigation/private'


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--repair-schema', action='store_true')
    args = parser.parse_args()
    key = Path('/root/.nr-ai-qa-dashscope-key')
    if not key.is_file() or key.stat().st_mode & 0o077:
        raise ValueError('CREDENTIAL_UNAVAILABLE_OR_INSECURE')
    path = ROOT / 'docs/final_completion/pusch_noise_llr_replay.json'
    observed = json.loads(path.read_text()); evidence = 'current:' + observed['run_id'] + ':' + hashlib.sha256(path.read_bytes()).hexdigest()
    order = json.loads((ROOT / 'docs/final_completion/pusch_noise_order_controls.json').read_text())
    process = json.loads((ROOT / 'docs/final_completion/pusch_noise_process_controls.json').read_text())
    experiments = catalog()
    context = {'task': 'DIAGNOSTIC_INVESTIGATION', 'scope': 'Three selected samples only; no product defect or population inference',
               'allowed_evidence_ids': [evidence], 'allowed_experiment_ids': ['NOISE-NUMERIC'],
               'experiments': [experiments['NOISE-NUMERIC']], 'budget': {'gpu_seconds': 0, 'tb': 0},
               'observation': {'reverse': [{'index': x['index'], 'errors': [y['measurement']['bit_errors'] for y in x['observations']]} for x in order['records']],
                               'isolated': [{'index': x['index'], 'mode': x['mode'], 'errors': x['observations'][0]['measurement']['bit_errors']} for x in process['records']],
                               'llr_replay': [{'index': x['index'], 'mode': x['mode'], 'errors': x['payload_bit_errors'], 'crc': x['crc']} for x in observed['records']]},
               'rules': ['Cite only the supplied evidence ID and registered experiment.',
                         'Distinguish numeric sensitivity from exact causal proof; scaled clean is approximate.',
                         'Only three selected samples were tested; do not generalize to BLER or claim a product defect.',
                         'Keep expected_discriminator below 180 characters; do not request GPU execution.']}
    if args.repair_schema:
        context['rules'] += ['Prior response rejected: explanation must contain no more than 500 characters.',
                             'Keep explanation under 400 characters without dropping evidence references or changing hypotheses.']
    os.environ['DASHSCOPE_API_KEY'] = key.read_text().strip()
    os.environ['LLM_MODEL'] = 'qwen3.8-flash'
    os.environ['LLM_BASE_URL'] = 'https://dashscope.aliyuncs.com/compatible-mode/v1'
    call_id = reserve(PRIVATE / 'live_call_ledger.sqlite')
    try:
        cfg = read_yaml(ROOT / 'configs/ai_config.yaml')['llm'] | {'max_retries': 0, 'max_completion_tokens': 1800}
        client = LlmClient('live', cfg, 'nrqa-completion-feedback-v1')
        store = FollowupStore(PRIVATE / 'followup.sqlite')
        result = ask(client, context, experiments, followup_store=store, investigation_id='NOISE-COMPLETION', proposal_id=call_id)
        private_path = PRIVATE / (call_id + '.json')
        private_path.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n'); os.chmod(private_path, 0o600)
        with sqlite3.connect(PRIVATE / 'live_call_ledger.sqlite') as db:
            db.execute('UPDATE calls SET status=? WHERE id=?', ('RECORDED', call_id))
        public = {k: result.get(k) for k in ('mode', 'accepted', 'rejected', 'response_sha256', 'calls')}
        for item in public.get('rejected', []): item.pop('detail', None)
        public.update({'call_id': call_id, 'source_run_id': observed['run_id'], 'evidence_id': evidence,
                       'scope': context['scope'], 'new_execution_from_this_proposal': 'NOT_EXECUTED',
                       'supplemental_review': 'PENDING_DETERMINISTIC_REVIEW', 'raw_response': 'PRIVATE'})
        name = 'live_pusch_feedback_repair.json' if args.repair_schema else 'live_pusch_feedback.json'
        (ROOT / 'docs/final_completion' / name).write_text(json.dumps(public, ensure_ascii=False, indent=2) + '\n')
        print(json.dumps({'call_id': call_id, 'accepted': len(result['accepted']), 'rejected': len(result['rejected']), 'calls': len(result['calls'])}))
    finally:
        os.environ.pop('DASHSCOPE_API_KEY', None)


if __name__ == '__main__': main()
