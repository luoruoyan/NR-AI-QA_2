"""Run the explicitly CPU-only LDPC/PUSCH supporting suites and bind the log to source."""
import hashlib
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys

from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.qa.runner import ROOT


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--run-id', default='host-validation-final')
    args = parser.parse_args()
    if not args.run_id or any(c not in 'abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-_' for c in args.run_id):
        raise ValueError('Invalid host validation run ID')
    target = ROOT / 'reports/ldpc_v1_1' / args.run_id
    target.mkdir(parents=True, exist_ok=False)
    argv = [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', '-m', 'not historical_evidence',
            '--junitxml', str(target / 'host_final_junit.xml'),
            'tests/ai', 'tests/coverage', 'tests/investigation', 'tests/regression', 'tests/dashboard', 'tests/ldpc_ai_qa',
            'tests/ldpc/test_boundaries.py::test_clause_exact_boundaries',
            'tests/ldpc/test_boundaries.py::test_rejects_non_schedulable_tbs_and_untrusted_expectation',
            'tests/ldpc/test_golden_cases.py::test_independent_crc16_check_value',
            'tests/ldpc/test_rate_matching.py::test_independent_circular_selection_sanity',
            'tests/ldpc/test_case_interface.py::test_all_requirements_and_profiles_link_both_directions',
            'tests/ldpc/test_case_interface.py::test_rejects_ambiguous_or_non_object_json']
    before = digest(source_manifest())
    env = dict(os.environ)
    for key in ('LLM_API_KEY', 'DASHSCOPE_API_KEY', 'OPENAI_API_KEY'):
        env.pop(key, None)
    with (target / 'host_tests.log').open('xb') as stream:
        completed = subprocess.run(argv, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, check=False)
    after = digest(source_manifest())
    proof = {'source_sha256': before, 'source_unchanged': before == after, 'returncode': completed.returncode,
             'log_file': 'host_tests.log', 'log_sha256': hashlib.sha256((target / 'host_tests.log').read_bytes()).hexdigest(),
             'script_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(), 'argv': argv,
             'execution_source': 'HOST_ONLY', 'gpu_execution': False}
    if before != after:
        proof['returncode'] = 1
    with (target / 'host_test_evidence.json').open('x') as stream:
        json.dump(proof, stream, indent=2)
        stream.write('\n')
    print(json.dumps({'returncode': proof['returncode'], 'source_sha256': before,
                      'log': str(target / 'host_tests.log')}))
    return proof['returncode']


if __name__ == '__main__':
    raise SystemExit(main())
