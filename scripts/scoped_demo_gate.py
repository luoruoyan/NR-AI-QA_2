"""Re-evaluate a clearly limited three-case demonstration with the existing gate engine."""
import hashlib
import json
from pathlib import Path

from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.case_qualification import qualify_case
from nr_ai_qa.regression.comparison import quality_verdicts
from nr_ai_qa.regression.execution_plan import validate_plan
from nr_ai_qa.regression.provenance import digest

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'reports/regression_v2/completion-pusch-targeted-20261204-r1'
MANDATORY = ('P01-GOLDEN', 'P04-DMRS', 'P04-SISO')


def scoped_verdict(rows):
    ids = [x['case_id'] for x in rows]
    if len(ids) != len(set(ids)) or not set(ids) <= set(MANDATORY): raise ValueError('Unexpected case set')
    return quality_verdicts(rows, 'NO_BASELINE', 'QUALIFICATION_ONLY', mandatory=MANDATORY, completed=ids)


def main():
    plan = json.loads((RUN / 'execution_plan.json').read_text()); validate_plan(plan)
    summary = json.loads((RUN / 'qualification_summary.json').read_text())
    before = json.loads((RUN / 'ldpc_source_manifest.json').read_text())
    after = json.loads((RUN / 'ldpc_source_manifest_after.json').read_text())
    if digest(before) != digest(after) or digest(before) != summary['source_sha256'] or digest(source_manifest()) != summary['source_sha256']:
        raise ValueError('Source binding mismatch')
    core_path = RUN / 'core_runtime_qualification.json'; core = json.loads(core_path.read_text())
    if core['status'] != 'CORE_RUNTIME_QUALIFIED' or core.get('failed_checks'):
        raise ValueError('Core runtime is not qualified')
    recorded = json.loads((RUN / 'pusch_gpu_results.json').read_text())['records']
    expected = {x['case_id']: x for x in plan['entries']}; verified = []
    for row in recorded:
        entry = expected[row['case_id']]
        checked = qualify_case(row, entry['input'], project=ROOT)
        if not set(entry['required_oracles']) <= set(checked['observed_oracles']):
            raise ValueError('Required oracle not qualified')
        if row.get('real_gpu') is not True: raise ValueError('Real GPU execution not recorded')
        verified.append(checked)
    result = {'kind': 'SCOPED_ENGINE_DECISION_NOT_FULL_REGRESSION_WORKFLOW',
              'purpose': 'Reviewable demonstration on three independently qualified PUSCH cases',
              'run_id': summary['run_id'], 'source_sha256': summary['source_sha256'],
              'plan_sha256': plan['plan_sha256'], 'mandatory_cases': list(MANDATORY),
              'qualified_cases': [x['case_id'] for x in verified if x['qualified']],
              'core_runtime': core['status'], 'core_record_sha256': hashlib.sha256(core_path.read_bytes()).hexdigest(),
              'verdicts': scoped_verdict(verified),
              'limitations': ['Does not qualify the full PUSCH/LDPC regression or missing original case evidence.',
                              'No comparable product-change baseline; no product change assessed.',
                              'LDPC remains represented by historical source-bound evidence.']}
    out = ROOT / 'docs/final_completion/scoped_demonstration_gate.json'
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'kind': result['kind'], 'verdicts': result['verdicts'], 'qualified_cases': result['qualified_cases']}))


if __name__ == '__main__': main()
