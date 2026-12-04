"""Budgeted, source-bound PUSCH LLR decoder replay; one fresh process per input."""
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
RUN_ID = 'pusch-llr-replay-20261204-r2'
FOLDER = ROOT / 'reports/final_investigation' / RUN_ID
PREVIOUS = ROOT / 'reports/final_investigation/pusch-reversal-controls-20261203-r2'
REG = ROOT / 'reports/final_investigation/final-regression-20261203-r1'


def sha(path): return hashlib.sha256(path.read_bytes()).hexdigest()


def build_jobs():
    return [{'job_id': f'{i}-{mode}', 'index': i, 'mode': mode, 'slots': 1, 'new_process': True}
            for i in (22, 24, 42) for mode in ('clean', 'biased', 'scaled_clean')]


def validate_jobs(jobs):
    if jobs != build_jobs() or len({x['job_id'] for x in jobs}) != 9:
        raise ValueError('Unregistered or duplicate replay jobs')


def prepare():
    import numpy as np
    from nr_ai_qa.qa.runner import hash_array
    if FOLDER.exists(): raise ValueError('Run already exists')
    old_plan = json.loads((PREVIOUS / 'plan.json').read_text())
    old_result = json.loads((PREVIOUS / 'worker_result.json').read_text())
    execution = json.loads((PREVIOUS / 'execution.json').read_text())
    if execution['returncode'] != 0 or not execution['source_unchanged'] or sha(PREVIOUS / 'private_arrays.npz') != old_result['arrays_sha256']:
        raise ValueError('Prior execution evidence not valid')
    samples = []; records = {x['index']: x for x in old_result['records']}
    with np.load(PREVIOUS / 'private_arrays.npz', allow_pickle=False) as arrays:
        for x in old_plan['samples']:
            i = x['index']; rec = records[i]
            if hash_array(arrays[str(i) + '_payload']) != rec['payload_sha256'] or hash_array(arrays[str(i) + '_iq']) != rec['iq_sha256']:
                raise ValueError('Prior frame binding missing')
            samples.append({'index': i, 'seed': x['seed'], 'case': x['case'],
                            'iq_sha256': rec['iq_sha256'], 'payload_sha256': rec['payload_sha256']})
    jobs = build_jobs(); validate_jobs(jobs)
    worker = ROOT / 'scripts/pusch_llr_replay_worker.py'
    body = {'run_id': RUN_ID, 'source_sha256': digest(source_manifest()), 'samples': samples, 'jobs': jobs,
            'sdk_commit': old_plan['sdk_commit'], 'platform_image_id': old_plan['platform_image_id'],
            'prior_plan_sha256': old_plan['plan_sha256'], 'prior_arrays_sha256': old_result['arrays_sha256'],
            'prior_arrays_path': 'reports/final_investigation/pusch-reversal-controls-20261203-r2/private_arrays.npz',
            'worker_sha256': sha(worker), 'driver_sha256': sha(Path(__file__)),
            'container_runner_sha256': sha(ROOT / 'scripts/run_qa_container.sh'),
            'scope': 'Decoder replay of selected saved LLRs; scaled clean is approximate equalizer output, not identical IQ processing'}
    plan = body | {'plan_sha256': canonical_plan_sha(body)}
    FOLDER.mkdir(parents=True, mode=0o700)
    (FOLDER / 'plan.json').write_text(json.dumps(plan, indent=2) + '\n')
    (FOLDER / 'worker.py').write_bytes(worker.read_bytes())
    print(json.dumps({'run_id': RUN_ID, 'plan_sha256': plan['plan_sha256'], 'jobs': 9, 'slots': 9}))


def execute():
    plan = json.loads((FOLDER / 'plan.json').read_text())
    if plan['plan_sha256'] != canonical_plan_sha({k: v for k, v in plan.items() if k != 'plan_sha256'}): raise ValueError('Plan mismatch')
    validate_jobs(plan['jobs'])
    if plan['run_id'] != RUN_ID or plan['source_sha256'] != digest(source_manifest()): raise ValueError('Source mismatch')
    for path, key in [(FOLDER / 'worker.py', 'worker_sha256'), (Path(__file__), 'driver_sha256'),
                      (ROOT / 'scripts/run_qa_container.sh', 'container_runner_sha256')]:
        if sha(path) != plan[key]: raise ValueError('Frozen execution code changed')
    if (FOLDER / 'started.json').exists(): raise ValueError('Existing batch needs manual review')
    if sum(x.snapshot()['remaining_slots'] for x in ledger_set(REG)) < 9: raise ValueError('Budget exhausted')
    (FOLDER / 'started.json').write_text(json.dumps({'plan_sha256': plan['plan_sha256'], 'jobs': 9}) + '\n')
    (FOLDER / 'source_manifest_before.json').write_text(json.dumps(source_manifest(), indent=2) + '\n')
    env = {k: os.environ[k] for k in ('PATH', 'HOME', 'LANG', 'LC_ALL') if k in os.environ}
    for job in plan['jobs']:
        if digest(source_manifest()) != plan['source_sha256']: raise ValueError('SOURCE_CHANGED_DURING_RUN')
        jid = job['job_id']; attempt = RUN_ID + '-' + jid
        sample, = [x for x in plan['samples'] if x['index'] == job['index']]
        input_sha = canonical_plan_sha({'job': job, 'sample': sample, 'prior_arrays_sha256': plan['prior_arrays_sha256']})
        ledger = allocate(REG / 'budget.lock', ledger_set(REG), attempt, jid, plan['plan_sha256'], 1, input_sha)
        cid = FOLDER / (jid + '.cid'); env['NRQA_CONTAINER_CIDFILE'] = str(cid)
        log = FOLDER / (jid + '.log'); rc = None; status = 'UNKNOWN'; start = time.monotonic()
        worker = (FOLDER / 'worker.py').relative_to(ROOT).as_posix(); folder = FOLDER.relative_to(ROOT).as_posix()
        code = 'import runpy;runpy.run_path(' + repr(worker) + ',run_name="__main__")'
        with log.open('w') as stream:
            try:
                with subprocess.Popen(['scripts/run_qa_container.sh', '-c', code, folder, jid], cwd=ROOT, env=env,
                                      stdout=stream, stderr=subprocess.STDOUT, start_new_session=True) as proc:
                    try: rc = proc.wait(timeout=600)
                    except (subprocess.TimeoutExpired, KeyboardInterrupt): GpuExecutor._cancel(proc, cid, stream, env); raise
                status = 'EXECUTED' if rc == 0 else 'FAILED'
            finally: ledger.finish(attempt, status)
        event = {'job_id': jid, 'status': status, 'returncode': rc, 'slots_reserved': 1,
                 'ledger': ledger.run_id, 'input_sha256': input_sha, 'log_sha256': sha(log),
                 'elapsed_seconds': round(time.monotonic() - start, 3)}
        with (FOLDER / 'journal.jsonl').open('a') as stream:
            stream.write(json.dumps(event) + '\n'); stream.flush(); os.fsync(stream.fileno())
        print(json.dumps(event), flush=True)
        if rc != 0 or not (FOLDER / (jid + '.json')).exists(): raise ValueError('Job failed; manual review required')
    (FOLDER / 'source_manifest_after.json').write_text(json.dumps(source_manifest(), indent=2) + '\n')


if __name__ == '__main__':
    parser = argparse.ArgumentParser(); parser.add_argument('action', choices=['prepare', 'execute'])
    {'prepare': prepare, 'execute': execute}[parser.parse_args().action]()
