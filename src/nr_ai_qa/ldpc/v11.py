"""Create the host-only LDPC V1.1 evidence snapshot and GPU authorization request."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess

from nr_ai_qa.ldpc.acceptance import acceptance_status
from nr_ai_qa.ldpc.bank import historical_pending
from nr_ai_qa.ldpc.cli import execution_bundle, source_manifest
from nr_ai_qa.ldpc.closure import HISTORICAL, audit_gaps, inspect_rv_arrays
from nr_ai_qa.ldpc.diagnostics import advise_diagnostic
from nr_ai_qa.ldpc.execution import freeze_plan
from nr_ai_qa.ldpc.model import verify_selection
from nr_ai_qa.qa.runner import ROOT, PINNED_COMMIT
from nr_ai_qa.regression.core_provenance import POLICY_SHA256
from nr_ai_qa.regression.provenance import digest


def write(path, data):
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False, allow_nan=False) + '\n')


def prepare(run_id, host_test_evidence=None):
    if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', run_id):
        raise ValueError('Invalid run ID')
    root = ROOT / 'reports/ldpc_v1_1' / run_id
    root.mkdir(parents=True, exist_ok=False)
    bundle = execution_bundle()
    candidates = {c['candidate_id']: c for c in bundle['candidates']}
    ids = ['LDPC-CLOSURE-MCS0-RV1', 'LDPC-CLOSURE-MCS0-RV2',
           'GENERATED-GOLD-QPSK-RV1', 'GENERATED-GOLD-QPSK-RV2', 'GENERATED-GOLD-QPSK-RV0',
           'GENERATED-GOLD-QPSK-RV3', 'BG-R067', 'BG-R067-ABOVE', 'GOLD-BG1',
           'SEG-BG2-TWO', 'F03-RV', 'F01-TB-CRC']
    if len(ids) != 12 or len(set(ids)) != 12 or set(ids) - candidates.keys():
        raise ValueError('Invalid candidate request')
    matched = verify_selection(bundle, ids)
    gap = audit_gaps()
    source = source_manifest()
    host_pass = False
    if host_test_evidence is not None:
        proof_path = Path(host_test_evidence).resolve()
        if not proof_path.is_relative_to((ROOT / 'reports/ldpc_v1_1').resolve()):
            raise ValueError('Host evidence outside report directory')
        proof = json.loads(proof_path.read_text())
        log = (proof_path.parent / proof['log_file']).resolve()
        if (not log.is_relative_to(proof_path.parent) or proof.get('returncode') != 0 or
            proof.get('source_unchanged') is not True or proof.get('gpu_execution') is not False or
            proof.get('execution_source') != 'HOST_ONLY' or proof.get('source_sha256') != digest(source) or
            hashlib.sha256(log.read_bytes()).hexdigest() != proof.get('log_sha256')):
            raise ValueError('Host evidence is invalid or uses another source')
        host_pass = True
    oracle_sha = hashlib.sha256((ROOT / 'src/nr_ai_qa/qa/oracle.py').read_bytes()).hexdigest()
    sdk_path = ROOT / 'sdk/aerial-cuda-accelerated-ran'
    sdk_commit = subprocess.check_output(['git', '-C', str(sdk_path), 'rev-parse', 'HEAD'], text=True).strip()
    tracked_changes = subprocess.check_output(['git', '-C', str(sdk_path), 'status', '--porcelain', '--untracked-files=no'], text=True)
    if sdk_commit != PINNED_COMMIT or tracked_changes.strip():
        raise ValueError('SDK commit or tracked worktree mismatch')
    identity = {'run_id': run_id, 'source_sha256': digest(source), 'oracle_sha256': oracle_sha,
                'model_sha256': digest(bundle['model']), 'candidate_pool_sha256': digest(bundle['candidates']),
                'policy_sha256': POLICY_SHA256, 'sdk_commit': sdk_commit}
    plan = freeze_plan(identity, 1, [candidates[cid]['input_parameters'] for cid in ids])
    historical = json.loads((HISTORICAL / 'gpu_results.json').read_text())
    rv1 = next(row for row in historical if row['case_id'] == 'GENERATED-GOLD-QPSK-RV1')
    arrays = ROOT / 'reports/ldpc_v1/ldpc-final-20261129-r5/round_01/evidence/GENERATED-GOLD-QPSK-RV1.npz'
    rv = inspect_rv_arrays(rv1, arrays)
    candidate = historical_pending()
    mock = advise_diagnostic(candidate['evidence_ids'][0], 'mock')
    replay_fixture = {'format_version': 1, 'prompt_version': 'ldpc-diagnostic-v1', 'source': 'offline_fixture',
        'responses': [{'purpose': 'triage', 'suite': 'ldpc', 'response': {
            'recommendations': [{'anomaly_id': 'BG-R067', 'hypothesis_ids': ['H-BG-DECODER-SLICE'],
              'evidence_ids': candidate['evidence_ids'], 'experiment_id': 'BG-DECODER',
              'action_type': 'INDEPENDENT_SDK_PROBE',
              'expected_discriminator': 'Compare raw decoder output and wrapper slice with payload and CRC.',
              'required_oracle_ids': ['DECODER_SLICE', 'PAYLOAD_CRC']}], 'explanation': 'Offline diagnostic fixture.'}}]}
    fixture_path = root / 'ai_replay_fixture.json'
    write(fixture_path, replay_fixture)
    replay = advise_diagnostic(candidate['evidence_ids'][0], 'replay', fixture_path)
    new_targets = {x['obligation_id'] for x in gap['targets']}
    # Host tests passing do not establish that all required recovery and bank integration is implemented.
    state = acceptance_status(host_pass=host_pass, gpu_authorized=False, gpu_complete=False, gaps=2)
    request = {'status': state['overall'], 'run_id': run_id,
        'requested_new_case_count': len(ids), 'requested_gpu_seconds': 300,
        'regression_node_count': 66, 'regression_gpu_seconds': 300,
        'statistical_tb_budget': {'ldpc_awgn': 488, 'pusch_awgn': 70, 'basis': 'existing test profiles and repeated AWGN-MID'},
        'budget_accounting_policy': 'Case IDs, clean/injected paths, statistical TBs, container processes and pytest nodes are separate counts.',
        'clean_injected_case_count': 2, 'max_llm_calls': 0,
        'case_ids': ids, 'case_inputs': [candidates[cid]['input_parameters'] for cid in ids],
        'case_requirements': [{'case_id': cid, 'required_oracles': candidates[cid]['expected_oracles'],
             'coverage_gain_if_pass': sorted(new_targets & set(verify_selection(bundle, [cid]))),
             'risk_priority': 'HIGH' if 'RV' in cid or cid.startswith('LDPC-CLOSURE') else 'MEDIUM',
             'estimated_gpu_cost': 'one case; fault cases include clean and injected paths'} for cid in ids],
        'selected_target_ids': sorted(new_targets & set(matched)),
        'source_sha256': identity['source_sha256'], 'oracle_sha256': oracle_sha,
        'model_sha256': identity['model_sha256'], 'candidate_pool_sha256': identity['candidate_pool_sha256'],
        'plan_sha256': plan['plan_sha256'], 'actual_gpu_execution': False,
        'note': 'Predicted gain is conditional; no GPU authorization or execution is implied.'}
    for name, value in [('release_candidate_source_manifest.json', source), ('run_identity.json', identity),
                        ('coverage_closure.json', gap), ('rv_host_diagnostic.json', rv),
                        ('regression_candidate.json', candidate), ('ai_investigation.json', {'mock': mock, 'replay': replay}),
                        ('frozen_plan.json', plan), ('ldpc_v1_1_gpu_execution_request.json', request),
                        ('acceptance.json', state)]:
        write(root / name, value)
    return root


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', required=True)
    parser.add_argument('--host-test-evidence', type=Path)
    args = parser.parse_args()
    print(prepare(args.run_id, args.host_test_evidence))


if __name__ == '__main__':
    main()
