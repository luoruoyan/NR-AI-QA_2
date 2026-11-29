"""Create a compact replay snapshot from an existing LDPC execution."""
import argparse
import hashlib
import json
from pathlib import Path

from nr_ai_qa.qa.runner import ROOT
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.ldpc.cli import source_manifest


def export(run_id):
    run = (ROOT / 'reports/ldpc_v1' / run_id).resolve()
    if not run.is_relative_to((ROOT / 'reports/ldpc_v1').resolve()):
        raise ValueError('Invalid run path')
    def read(name):
        return json.loads((run / name).read_text())
    summary = read('workflow_summary.json')
    rows = read('gpu_results.json')
    investigation = read('investigation.json')
    requirements = read('requirements.json')
    ai = read('ai_risk_requests.json')
    current_source = digest(source_manifest())
    data = {'schema_version': 1, 'execution_source': 'REPLAY', 'run_id': run_id,
            'current_source_qualification': {'source_sha256': current_source,
                'status': 'SOURCE_MATCH' if current_source == summary['source_sha256'] else 'GPU_REQUALIFICATION_REQUIRED'},
            'source_sha256': summary['source_sha256'],
            'coverage': {key: {k: value[k] for k in ('target_count', 'exercised_count', 'verified_count')}
                         for key, value in summary['coverage'].items()},
            'gaps': [{'category': key, 'obligation_id': oid} for key, value in summary['coverage'].items() for oid in value['gaps']],
            'requirements': [{k: r.get(k) for k in ('requirement_id', 'standard_version', 'clause', 'coverage')} for r in requirements],
            'cases': [{'case_id': r['case_id'], 'source': 'REAL_GPU', 'status': r['qualification']['status'],
                       'tb_size': r['result']['test_parameters']['tb_size'], 'rv': r['result']['test_parameters']['rv'],
                       'bg': r['result']['actual_result'].get('native_bg'),
                       'oracle_qualified_obligations': len(r['qualification']['qualified_obligations']),
                       'evidence_id': r['evidence_id']} for r in rows],
            'faults': [{'case_id': r['case_id'], 'detection': (r['qualification'].get('fault') or {}).get('detected'),
                        'status': r['qualification']['status']} for r in rows if r['result']['test_parameters']['test_type'] == 'fault'],
            'ai': {k: ai.get(k) for k in ('mode', 'status', 'priority_ids', 'live_calls')},
            'investigation': investigation, 'regression_candidates': investigation['regression_candidates'],
            'quality_gates': {'current': summary['status'], 'core_provenance': summary['core_status'],
                              'differential': 'NO_BASELINE', 'change': 'NOT_ASSESSED'},
            'limitations': ['Coverage applies to the declared profile domain.', 'Scheduled BG-R067 impact is unresolved.',
                            'Full parity and unsupported fault hooks are not qualified.']}
    output = ROOT / 'data/replay/ldpc'
    output.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()
    (output / 'snapshot.json').write_bytes(raw)
    (output / 'snapshot.sha256').write_text(hashlib.sha256(raw).hexdigest() + '\n')
    return output


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--run-id', required=True)
    args = parser.parse_args()
    print(export(args.run_id))


if __name__ == '__main__':
    main()
