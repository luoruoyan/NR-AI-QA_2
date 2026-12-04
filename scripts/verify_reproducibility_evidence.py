"""Offline verification of published synthetic-input investigation artifacts."""
import hashlib
import json
import re
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def redact_text(text, secrets=()):
    rules = [
        (r'(?im)(authorization\s*[:=]\s*(?:bearer\s+)?)[^\s,;]+', r'\1[REDACTED]'),
        (r'(?im)((?:api[_-]?key|access[_-]?token|password|secret)\s*[:=]\s*[\"\']?)[^\s,;\"\']+', r'\1[REDACTED]'),
        (r'(?i)\b(?:sk-|ghp_|github_pat_)[A-Za-z0-9_-]{16,}', '[REDACTED_TOKEN]'),
        (r"(?i)(hostname\s*=\s*[\"'])([^\"']+)([\"'])", r'\1[PRIVATE_HOST]\3'),
        (r'/(?:root|home|workspace|mnt|tmp|opt)/[^\s\"\'<>:,)]+', '[PRIVATE_PATH]'),
        (r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b', '[REDACTED_EMAIL]'),
        (r'\b(?:10\.\d{1,3}\.\d{1,3}\.\d{1,3}|192\.168\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})\b', '[PRIVATE_IP]'),
    ]
    count = 0
    for pattern, replacement in rules:
        text, n = re.subn(pattern, replacement, text); count += n
    for secret in secrets:
        if secret and secret in text:
            n = text.count(secret); text = text.replace(secret, '[REDACTED_SECRET]'); count += n
    return text, count


def bit_errors(a, b):
    a, b = np.asarray(a, dtype=np.uint8).ravel(), np.asarray(b, dtype=np.uint8).ravel()
    if a.shape != b.shape: raise ValueError('payload shape mismatch')
    return int(np.unpackbits(np.bitwise_xor(a, b)).sum())


def verify_bundle(root=ROOT):
    root = Path(root); bundle = root / 'evidence/reproducibility'
    manifest = json.loads((bundle / 'manifest.json').read_text())
    result = {'arrays_verified': 0, 'logs_verified': 0, 'ai_records_verified': 0,
              'runners_verified': 0, 'junit_nodes_verified': 0, 'llr_replay_cases_verified': 0,
              'noise_order_observations_verified': 0, 'bg_points_verified': 0,
              'reproduction_observations_verified': 0, 'coverage_pusch_cases_verified': 0,
              'coverage_ldpc_cases_verified': 0, 'coverage_case_records_verified': 0, 'failures': []}
    for item in manifest['artifacts']:
        path = (bundle / item['public_path']).resolve()
        if not path.is_relative_to(bundle.resolve()) or not path.is_file() or sha(path) != item['public_sha256']:
            result['failures'].append(item['public_path']); continue
        kind = item['kind']
        if kind in ('ORIGINAL_ARRAY','ORIGINAL_COVERAGE_ARRAY'):
            if item['public_sha256'] != item['original_sha256']:
                result['failures'].append(item['public_path'] + ':original hash'); continue
            with np.load(path, allow_pickle=False) as data:
                fields = {name: {'shape': list(data[name].shape), 'dtype': str(data[name].dtype)} for name in data.files}
            if fields != item['arrays']:
                result['failures'].append(item['public_path'] + ':array metadata'); continue
            result['arrays_verified'] += 1
        elif kind == 'SANITIZED_LOG': result['logs_verified'] += 1
        elif kind == 'SANITIZED_AI_RECORD': result['ai_records_verified'] += 1
        elif kind == 'SANITIZED_CASE_RECORD': result['coverage_case_records_verified'] += 1
        elif kind == 'SANITIZED_JUNIT':
            import xml.etree.ElementTree as ET
            try:
                xml = ET.fromstring(path.read_bytes())
                cases = xml.findall('.//testcase')
                if len(cases) != 1 or cases[0].find('failure') is not None or cases[0].find('error') is not None or cases[0].find('skipped') is not None:
                    result['failures'].append(item['public_path'] + ':node outcome'); continue
            except ET.ParseError:
                result['failures'].append(item['public_path'] + ':invalid XML'); continue
            result['junit_nodes_verified'] += 1
        elif kind == 'ORIGINAL_TEST_RUNNER': result['runners_verified'] += 1
    if result['failures']:
        return result
    # Bind each coverage array back to the recorded case evidence and field hashes.
    snapshot=json.loads((root/'data/replay/final_release/snapshot.json').read_text())
    cases={(scenario,row['run_id'],row['case_id']):row for scenario in ('PUSCH','LDPC')
           for row in snapshot['scenarios'][scenario]['cases']}
    case_records={(x['scenario'],x['run_id'],x['case_id']):x for x in manifest['artifacts'] if x['kind']=='SANITIZED_CASE_RECORD'}
    for item in (x for x in manifest['artifacts'] if x['kind']=='ORIGINAL_COVERAGE_ARRAY'):
        key=(item['scenario'],item['run_id'],item['case_id']); recorded=cases.get(key); record=case_records.get(key)
        if not recorded or not record or record['original_sha256']!=recorded['evidence_sha256'] or item['source_sha256']!=recorded['source_sha256']:
            result['failures'].append(str(key)+':case binding');continue
        evidence=json.loads((bundle/record['public_path']).read_text())['actual_result']
        evidence_keys={'payload_bytes':'payload_sha256','encoded':'encoded_sha256',
                       'matched':'matched_sha256','received_bytes':'received_sha256'}
        with np.load(bundle/item['public_path'],allow_pickle=False) as arrays:
            valid=True
            for proof in item['preexisting_array_field_hashes']:
                name=proof['field']; expected=evidence['frames'][0]['iq_sha256'] if name=='iq' else evidence[evidence_keys[name]]
                if proof['sha256']!=expected or hashlib.sha256(arrays[name].tobytes()).hexdigest()!=expected:
                    result['failures'].append(str(key)+':'+name);valid=False
            if valid: result['coverage_'+item['scenario'].lower()+'_cases_verified']+=1
    base = root / 'evidence/investigations'
    replay = json.loads((base/'pusch_noise/llr_replay_results.json').read_text())
    for row in replay['records']:
        p = bundle/'arrays/pusch_noise/llr_replay'/f"{row['job_id']}.npz"
        with np.load(p, allow_pickle=False) as data:
            if bit_errors(data['tx_payload'],data['decoded_payload']) != row['payload_bit_errors'] or data['crc'].tolist() != row['crc']:
                result['failures'].append(row['job_id'] + ':LLR replay'); continue
        result['llr_replay_cases_verified'] += 1
    for name in ('order_control_results.json','process_control_results.json'):
        rows = json.loads((base/'pusch_noise'/name).read_text())['records']
        for row in rows:
            with np.load(bundle/'arrays/pusch_noise/order_controls'/f"{row['job_id']}.npz",allow_pickle=False) as data:
                for observation in row['observations']:
                    label=observation['label']; expected=observation['measurement']
                    if bit_errors(data['tx_payload'],data[label+'_payload']) != expected['bit_errors'] or data[label+'_crc'].tolist() != expected['crc']:
                        result['failures'].append(row['job_id']+':'+label); continue
                    result['noise_order_observations_verified'] += 1
    bg = json.loads((base/'ldpc_bg_boundary/scan_and_decoder_results.json').read_text())
    with np.load(bundle/'arrays/ldpc_bg_boundary/scan_and_decoder.npz',allow_pickle=False) as data:
        for i,row in enumerate(bg['boundary_records']):
            if list(data[f'point_{i}_encoded'].shape) != row['encoded_shape']:
                result['failures'].append(f'bg point {i}'); continue
            result['bg_points_verified'] += 1
        decoder=bg['decoder']
        if bit_errors(data['decoder_payload'],data['decoder_recovered']) != decoder['payload_bit_errors'] or int(data['decoder_crc'].ravel()[0]) != decoder['tb_crc']:
            result['failures'].append('bg decoder payload/crc')
        if bool(np.array_equal(data['decoder_raw'][:len(data['decoder_wrapped'])],data['decoder_wrapped'])) != decoder['raw_wrapper_prefix_equal']:
            result['failures'].append('bg decoder wrapper')
    reproduction = json.loads((base/'pusch_noise/reproduction_results.json').read_text())
    with np.load(bundle/'arrays/pusch_noise/reproduction_three_frames.npz',allow_pickle=False) as data:
        for row in reproduction['records']:
            idx=str(row['index']); payload=data[idx+'_payload']
            for label,expected in row['observations'].items():
                if bit_errors(payload,data[idx+'_'+label+'_payload']) != expected['bit_errors']:
                    result['failures'].append('reproduction '+idx+':'+label); continue
                result['reproduction_observations_verified'] += 1
    return result


if __name__ == '__main__':
    result = verify_bundle(); print(json.dumps(result, ensure_ascii=False, indent=2))
    if result['failures']: raise SystemExit(1)
