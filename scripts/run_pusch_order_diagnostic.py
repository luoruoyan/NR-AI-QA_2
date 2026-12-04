"""Freeze and budget per-process PUSCH order controls against saved evidence."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import subprocess
import time

from nr_ai_qa.ai.gpu_execution import GpuExecutor
from nr_ai_qa.ldpc.cli import source_manifest
from nr_ai_qa.regression.provenance import digest
from scripts.budgeted_gpu_pytest import allocate, canonical_plan_sha, ledger_set

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = 'pusch-order-process-20261204-r1'
FOLDER = ROOT / 'reports/final_investigation' / RUN_ID
PRIOR = ROOT / 'reports/final_investigation/pusch-reversal-controls-20261203-r2'
REG = ROOT / 'reports/final_investigation/final-regression-20261203-r1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def build_jobs(indices):
    return [{'job_id': f'{i}-{mode}', 'index': i, 'mode': mode, 'slots': slots, 'new_process': True}
            for i in indices for mode, slots in [('reverse', 3), ('clean_only', 1), ('biased_only', 1)]]


def validate_jobs(jobs):
    ids = [x['job_id'] for x in jobs]
    if len(ids) != len(set(ids)) or len(jobs) != 9:
        raise ValueError('Unexpected or duplicate jobs')
    if jobs != build_jobs([22, 24, 42]) or sum(x['slots'] for x in jobs) != 15:
        raise ValueError('Unexpected order, receiver count or budget')


def prepare():
    import numpy as np
    from nr_ai_qa.qa.runner import hash_array
    if FOLDER.exists():
        raise ValueError('Run already exists; manual review required')
    prior_plan = json.loads((PRIOR / 'plan.json').read_text())
    previous = json.loads((PRIOR / 'worker_result.json').read_text())
    execution = json.loads((PRIOR / 'execution.json').read_text())
    if execution['returncode'] != 0 or not execution['source_unchanged'] or previous['arrays_sha256'] != sha(PRIOR / 'private_arrays.npz'):
        raise ValueError('Prior execution or array binding failed')
    if previous['plan_sha256'] != prior_plan['plan_sha256']:
        raise ValueError('Prior plan binding failed')
    records = {x['index']: x for x in previous['records']}; samples = []
    with np.load(PRIOR / 'private_arrays.npz', allow_pickle=False) as arrays:
        for row in prior_plan['samples']:
            i = row['index']; rec = records[i]
            iq = hash_array(arrays[str(i) + '_iq']); payload = hash_array(arrays[str(i) + '_payload'])
            if iq != rec['iq_sha256'] or iq != row['historical_iq_sha256'] or payload != rec['payload_sha256']:
                raise ValueError('Prior IQ/payload binding failed')
            samples.append({'index': i, 'seed': row['seed'], 'case': row['case'],
                            'iq_sha256': iq, 'payload_sha256': payload})
    jobs = build_jobs([22, 24, 42]); validate_jobs(jobs)
    worker = ROOT / 'scripts/pusch_order_process_worker.py'
    body = {'run_id': RUN_ID, 'source_sha256': digest(source_manifest()), 'samples': samples, 'jobs': jobs,
            'sdk_commit': prior_plan['sdk_commit'], 'platform_image_id': prior_plan['platform_image_id'],
            'prior_plan_sha256': prior_plan['plan_sha256'], 'prior_array_sha256': previous['arrays_sha256'],
            'worker_sha256': sha(worker), 'driver_sha256': sha(Path(__file__)),
            'container_runner_sha256': sha(ROOT / 'scripts/run_qa_container.sh'),
            'scope': 'Selected IQ- and current-payload-bound samples; order/process diagnostics, not population inference'}
    plan = body | {'plan_sha256': canonical_plan_sha(body)}
    FOLDER.mkdir(parents=True, mode=0o700)
    (FOLDER / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    (FOLDER / 'worker.py').write_bytes(worker.read_bytes())
    print(json.dumps({'run_id': RUN_ID, 'plan_sha256': plan['plan_sha256'], 'slots': 15, 'jobs': 9}))


def execute():
    plan = json.loads((FOLDER / 'plan.json').read_text())
    if plan['plan_sha256'] != canonical_plan_sha({k: v for k, v in plan.items() if k != 'plan_sha256'}):
        raise ValueError('Frozen plan hash mismatch')
    validate_jobs(plan['jobs'])
    if plan['run_id'] != RUN_ID or plan['source_sha256'] != digest(source_manifest()):
        raise ValueError('Source or run binding mismatch')
    for path, key in [(FOLDER / 'worker.py', 'worker_sha256'), (Path(__file__), 'driver_sha256'),
                      (ROOT / 'scripts/run_qa_container.sh', 'container_runner_sha256')]:
        if sha(path) != plan[key]: raise ValueError('Frozen execution file changed')
    if (FOLDER / 'started.json').exists(): raise ValueError('Existing batch requires manual review')
    remaining = sum(x.snapshot()['remaining_slots'] for x in ledger_set(REG))
    if remaining < 15: raise ValueError('Insufficient authorization')
    (FOLDER / 'started.json').write_text(json.dumps({'plan_sha256': plan['plan_sha256'], 'jobs': 9}) + '\n')
    (FOLDER / 'source_manifest_before.json').write_text(json.dumps(source_manifest(), indent=2) + '\n')
    env = {k: os.environ[k] for k in ('PATH', 'HOME', 'LANG', 'LC_ALL') if k in os.environ}
    for job in plan['jobs']:
        if digest(source_manifest()) != plan['source_sha256']: raise ValueError('SOURCE_CHANGED_DURING_RUN')
        job_id = job['job_id']; attempt = RUN_ID + '-' + job_id
        sample, = [x for x in plan['samples'] if x['index'] == job['index']]
        input_sha = canonical_plan_sha({'job': job, 'case': sample})
        ledger = allocate(REG / 'budget.lock', ledger_set(REG), attempt, job_id, plan['plan_sha256'], job['slots'], input_sha)
        cid = FOLDER / (job_id + '.cid'); env['NRQA_CONTAINER_CIDFILE'] = str(cid)
        log = FOLDER / (job_id + '.log'); rc = None; status = 'UNKNOWN'; start = time.monotonic()
        worker = (FOLDER / 'worker.py').relative_to(ROOT).as_posix()
        folder = FOLDER.relative_to(ROOT).as_posix()
        code = 'import runpy;runpy.run_path(' + repr(worker) + ',run_name="__main__")'
        cmd = ['scripts/run_qa_container.sh', '-c', code, folder, job_id]
        with log.open('w') as stream:
            try:
                with subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=stream, stderr=subprocess.STDOUT, start_new_session=True) as proc:
                    try: rc = proc.wait(timeout=600)
                    except (subprocess.TimeoutExpired, KeyboardInterrupt): GpuExecutor._cancel(proc, cid, stream, env); raise
                status = 'EXECUTED' if rc == 0 else 'FAILED'
            finally:
                ledger.finish(attempt, status)
        entry = {'job_id': job_id, 'status': status, 'returncode': rc, 'slots_reserved': job['slots'],
                 'ledger': ledger.run_id, 'input_sha256': input_sha, 'log_sha256': sha(log),
                 'elapsed_seconds': round(time.monotonic() - start, 3)}
        with (FOLDER / 'journal.jsonl').open('a') as stream:
            stream.write(json.dumps(entry) + '\n'); stream.flush(); os.fsync(stream.fileno())
        print(json.dumps(entry), flush=True)
        if rc != 0 or not (FOLDER / (job_id + '.json')).exists(): raise ValueError('Job failed; manual review')
    (FOLDER / 'source_manifest_after.json').write_text(json.dumps(source_manifest(), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['prepare', 'execute'])
    {'prepare': prepare, 'execute': execute}[parser.parse_args().action]()
