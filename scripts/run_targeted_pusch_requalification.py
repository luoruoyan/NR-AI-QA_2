"""Admit three missing-evidence profiles through the existing formal batch runner."""
import argparse
import hashlib
import json
import time
from pathlib import Path

from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.case_registry import registry
from nr_ai_qa.regression.execution_plan import freeze, validate_plan
from nr_ai_qa.regression.provenance import digest
from scripts.budgeted_gpu_pytest import allocate, canonical_plan_sha, ledger_set

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = 'completion-pusch-targeted-20261204-r1'
FOLDER = ROOT / 'reports/regression_v2' / RUN_ID
REG = ROOT / 'reports/final_investigation/final-regression-20261203-r1'
IDS = ['P01-GOLDEN', 'P04-DMRS', 'P04-SISO']


def build_plan():
    rows = registry()
    change = {'scenario': 'harness', 'run_id': RUN_ID, 'source_type': 'QUALIFICATION_ONLY'}
    impact = {'status': 'SCENARIO_ANALYZED', 'stage': 'qualification',
              'mandatory_targets': ['pusch_golden', 'dmrs', 'receiver_neighbor']}
    plan = freeze(change, impact, {'selected': IDS}, rows)
    validate_plan(plan, rows)
    return plan


def planned_slots(plan):
    counts = {'P01-GOLDEN': 1, 'P04-DMRS': 3, 'P04-SISO': 3}
    if {x['case_id'] for x in plan['entries']} != set(counts): raise ValueError('Unexpected profile')
    return sum(counts[x['case_id']] for x in plan['entries']) + 4


def prepare():
    if FOLDER.exists(): raise ValueError('Run already exists')
    plan = build_plan(); slots = planned_slots(plan)
    inventory = json.loads((ROOT / 'docs/final_completion/full_regression_node_inventory.json').read_text())
    missing = {cid for x in inventory if x['evidence_qualification'] == 'NOT_ASSESSED_CASE_EVIDENCE' for cid in x['case_ids']}
    if not set(IDS) <= missing: raise ValueError('Target is not identified as missing case evidence')
    before = source_manifest()
    body = {'run_id': RUN_ID, 'plan': plan, 'source_sha256': digest(before), 'slots': slots,
            'budget_breakdown': {'P01-GOLDEN': 1, 'P04-DMRS': 3, 'P04-SISO': 3, 'SDK_PROBE': 4},
            'driver_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'container_runner_sha256': hashlib.sha256((ROOT / 'scripts/run_qa_container.sh').read_bytes()).hexdigest(),
            'scope': 'Targeted new profile results; do not replace original pytest node evidence'}
    body['admission_sha256'] = canonical_plan_sha(body)
    FOLDER.mkdir(parents=True, mode=0o700)
    (FOLDER / 'admission.json').write_text(json.dumps(body, indent=2) + '\n')
    (FOLDER / 'execution_plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    (FOLDER / 'ldpc_source_manifest.json').write_text(json.dumps(before, indent=2) + '\n')
    print(json.dumps({'run_id': RUN_ID, 'plan_sha256': plan['plan_sha256'], 'slots': slots}))


def execute():
    from nr_ai_qa.regression.batch_execution import execute_profiles
    admission = json.loads((FOLDER / 'admission.json').read_text()); plan = admission['plan']
    if admission['admission_sha256'] != canonical_plan_sha({k: v for k, v in admission.items() if k != 'admission_sha256'}): raise ValueError('Admission changed')
    validate_plan(plan, registry())
    if admission['source_sha256'] != digest(source_manifest()) or admission['driver_sha256'] != hashlib.sha256(Path(__file__).read_bytes()).hexdigest(): raise ValueError('Source changed')
    if admission['container_runner_sha256'] != hashlib.sha256((ROOT / 'scripts/run_qa_container.sh').read_bytes()).hexdigest(): raise ValueError('Runner changed')
    if (FOLDER / 'started.json').exists(): raise ValueError('Existing attempt requires manual review')
    slots = planned_slots(plan)
    input_sha = digest([x['input_sha256'] for x in plan['entries']])
    ledger = allocate(REG / 'budget.lock', ledger_set(REG), RUN_ID + '-attempt', 'PUSCH-THREE-PLUS-PROBE', plan['plan_sha256'], slots, input_sha)
    (FOLDER / 'started.json').write_text(json.dumps({'ledger': ledger.run_id, 'slots': slots}) + '\n')
    status = 'UNKNOWN'; results = []; error = None
    try:
        results = execute_profiles(plan, plan['entries'], FOLDER, time.monotonic() + 600)
        status = 'EXECUTED'
    except Exception as exc:
        status = 'FAILED'; error = type(exc).__name__ + ': ' + str(exc)[:500]
    finally:
        ledger.finish(RUN_ID + '-attempt', status)
        after = source_manifest()
        (FOLDER / 'ldpc_source_manifest_after.json').write_text(json.dumps(after, indent=2) + '\n')
        core_path = FOLDER / 'core_runtime_qualification.json'
        core = json.loads(core_path.read_text()) if core_path.exists() else {'status': 'NOT_ASSESSED'}
        result = {'run_id': RUN_ID, 'execution_status': status, 'error': error, 'slots_reserved': slots,
                  'source_sha256': admission['source_sha256'], 'source_unchanged': digest(after) == admission['source_sha256'],
                  'plan_sha256': plan['plan_sha256'], 'core_runtime_status': core['status'], 'case_results': results}
        (FOLDER / 'qualification_summary.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, ensure_ascii=False))
    if status != 'EXECUTED': raise RuntimeError('Targeted batch failed; manual review required')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['prepare', 'execute'])
    {'prepare': prepare, 'execute': execute}[parser.parse_args().action]()
