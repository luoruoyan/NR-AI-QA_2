"""Audit the frozen node journal; never infer case evidence from pytest PASS."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
RUN = ROOT / 'reports/final_investigation/final-regression-20261203-r1'
OUT = ROOT / 'docs/final_completion'

HOST = {
    'test_clause_exact_boundaries', 'test_rejects_non_schedulable_tbs_and_untrusted_expectation',
    'test_all_requirements_and_profiles_link_both_directions', 'test_rejects_ambiguous_or_non_object_json',
    'test_invalid_rv_is_classified_without_calling_gpu', 'test_independent_crc16_check_value',
    'test_independent_circular_selection_sanity', 'test_p04_invalid_input_rejected_before_receiver',
    'test_invalid_external_cases_do_not_initialize_gpu', 'test_requirement_map_matches_profiles',
}
COMPONENT = {'test_native_bg_boundaries', 'test_native_and_python_bg_disagree_at_release17_threshold',
             'test_segmentation_and_filler', 'test_gpu_rate_matching_every_rv', 'test_real_circular_repetition'}
STAT = {'test_awgn_smoke_is_inconclusive', 'test_awgn_statistics', 'test_awgn_reproducible_point',
        'test_p03_gpu_awgn_statistics'}
FAULT = {'test_fault_detected_consistently_by_data', 'test_p05_detects_repeated_output_change'}
INTEGRATION = {'test_json_profile_uses_trusted_oracle_and_reports', 'test_p04_json_validate_execute_collect'}
E2E = {'test_golden_qpsk', 'test_golden_bg1', 'test_p04_legal_parameter_variations',
       'test_p01_gpu_golden', 'test_p02_gpu_receivers_on_same_iq'}


def classify_node(node):
    name = node.split('::')[-1].split('[')[0]
    for typ, names in [('HOST_ONLY', HOST), ('GPU_COMPONENT', COMPONENT), ('GPU_STATISTICAL', STAT),
                       ('CONTROLLED_FAULT', FAULT), ('INTEGRATION', INTEGRATION), ('GPU_END_TO_END', E2E)]:
        if name in names:
            return typ
    return 'UNCLASSIFIED_REVIEW_REQUIRED'


def planned_case_ids(node):
    """Project identities from the frozen test contract, not from an imagined result."""
    name = node.split('::')[-1].split('[')[0]
    parameter = node.partition('[')[2].rpartition(']')[0]
    fixed = {'test_awgn_smoke_is_inconclusive': 'AWGN-SMOKE',
             'test_awgn_reproducible_point': 'AWGN-MID',
             'test_native_and_python_bg_disagree_at_release17_threshold': 'BG-R067',
             'test_json_profile_uses_trusted_oracle_and_reports': 'JSON-GOLD-001',
             'test_golden_qpsk': 'GOLD-QPSK', 'test_golden_bg1': 'GOLD-BG1',
             'test_real_circular_repetition': 'RV-BG2-REPEAT',
             'test_p04_json_validate_execute_collect': 'P04-MCS',
             'test_p01_gpu_golden': 'P01-GOLDEN', 'test_p02_gpu_receivers_on_same_iq': 'P02-CONSISTENCY'}
    if name in fixed: return [fixed[name]]
    if name == 'test_awgn_statistics' and parameter in {'LOW', 'MID', 'HIGH'}: return ['AWGN-' + parameter]
    if name == 'test_gpu_rate_matching_every_rv':
        match = re.fullmatch(r'([0-3])-([12])-start_factors[01]', parameter)
        return [f'RV-BG{match[2]}-{match[1]}'] if match else []
    patterns = {'test_native_bg_boundaries': r'(BG-[A-Z0-9-]+)-[12]',
                'test_segmentation_and_filler': r'(SEG-BG[12]-(?:ONE|TWO|FOUR))-\d+-\d+-\d+',
                'test_fault_detected_consistently_by_data': r'(FAULT-(?:RM|CRC)-FLIP)-.*',
                'test_p03_gpu_awgn_statistics': r'(P03-(?:SMOKE-MID|MID))',
                'test_p05_detects_repeated_output_change': r'(P05-(?:DMRS|NOISE)-FAULT)-.*',
                'test_p04_legal_parameter_variations': r'(P04-(?:MCS|PRB|DMRS|SISO))'}
    match = re.fullmatch(patterns[name], parameter) if name in patterns else None
    return [match[1]] if match else []


def file_check(path, expected):
    if not path.is_file():
        return 'MISSING_UNRECOVERABLE'
    return 'PRESENT_VERIFIED' if hashlib.sha256(path.read_bytes()).hexdigest() == expected else 'PRESENT_UNVERIFIED'


def inspect_node(row, log, xml):
    typ = classify_node(row['node_id'])
    log_state = file_check(log, row['log_sha256'])
    xml_state = file_check(xml, row['junit_sha256'])
    try:
        root = ET.parse(xml).getroot()
        cases = root.findall('.//testcase')
        assertion_passed = (len(cases) == 1 and not any(cases[0].find(x) is not None
                            for x in ('failure', 'error', 'skipped')))
    except (ET.ParseError, OSError):
        assertion_passed = False
    evidence_good = log_state == xml_state == 'PRESENT_VERIFIED' and assertion_passed
    host = typ == 'HOST_ONLY'
    return {
        'node_id': row['node_id'], 'test_type': typ,
        'scenario': 'LDPC' if '/ldpc/' in row['node_id'] else 'PUSCH',
        'actual_execution': 'PYTEST_PASSED' if evidence_good else 'EVIDENCE_INVALID_OR_INCOMPLETE',
        'gpu_required': 'NO' if host else ('UNKNOWN' if typ == 'UNCLASSIFIED_REVIEW_REQUIRED' else 'YES'),
        'gpu_dispatch_observed': 'NOT_APPLICABLE' if host else 'NOT_RECORDED_PER_CASE',
        'case_ids': planned_case_ids(row['node_id']),
        'case_identity_scope': 'FROZEN_TEST_SOURCE_CONTRACT_NOT_A_SAVED_CASE_RESULT',
        'input_hashes': [], 'oracle_refs': [], 'result_refs': [],
        'artifacts': {'node_log': log_state, 'junit': xml_state,
                      'case_raw_result': 'NOT_APPLICABLE' if host else 'MISSING_UNRECOVERABLE',
                      'case_input_hash': 'NOT_APPLICABLE' if host else 'MISSING_UNRECOVERABLE',
                      'case_oracle_result': 'NOT_APPLICABLE' if host else 'MISSING_UNRECOVERABLE'},
        'case_evidence_scope': 'Original node container; no per-case artifacts preserved in its run directory',
        'evidence_qualification': ('QUALIFIED_HOST_ASSERTION' if host and evidence_good else
                                   'NOT_ASSESSED_CASE_EVIDENCE' if evidence_good else 'UNQUALIFIED'),
    }


def main():
    from nr_ai_qa.qa.runner import load_profiles, validate_case
    from nr_ai_qa.qa.pusch_oracle import load_pusch_profiles
    from nr_ai_qa.cli import load_json_case
    from nr_ai_qa.regression.provenance import digest as object_digest
    plan = json.loads((RUN / 'plan.json').read_text())
    report = json.loads((ROOT / 'docs/final_investigation/full_gpu_regression.json').read_text())
    events = [json.loads(line) for line in (RUN / 'events.jsonl').read_text().splitlines()]
    if len(plan['nodes']) != len(report['nodes']) or len(events) != len(plan['nodes']):
        raise ValueError('Node plan, report and exit journal do not have equal counts')
    body = {k: v for k, v in plan.items() if k != 'plan_sha256'}
    digest = hashlib.sha256(json.dumps(body, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()).hexdigest()
    if digest != plan['plan_sha256']:
        raise ValueError('Frozen plan hash mismatch')
    before = (RUN / 'source_manifest_before.json').read_bytes()
    after = (RUN / 'source_manifest_after.json').read_bytes()
    if before != after:
        raise ValueError('Pre/post source manifests differ')
    source_files = {x['relative_path']: x['sha256'] for x in json.loads(before)['files']}
    for config in ('configs/ldpc_profiles.yaml', 'configs/pusch_profiles.yaml', 'configs/ldpc_case_example.json'):
        if file_check(ROOT / config, source_files[config]) != 'PRESENT_VERIFIED':
            raise ValueError('Source-bound candidate configuration changed')
    profiles = load_profiles() | load_pusch_profiles()
    example = load_json_case(ROOT / 'configs/ldpc_case_example.json')
    profiles[example['case_id']] = example
    targeted_path = OUT / 'targeted_pusch_qualification.json'
    targeted = json.loads(targeted_path.read_text()) if targeted_path.is_file() else {'cases': []}
    targeted_by_id = {x['case_id']: x for x in targeted['cases']}
    inventory = []
    for i, (expected, row, event) in enumerate(zip(plan['nodes'], report['nodes'], events)):
        node = expected['node_id']
        if node != row['node_id'] or node != event['node_id'] or event['returncode'] != 0:
            raise ValueError('Node identity or exit journal mismatch')
        short = hashlib.sha256(node.encode()).hexdigest()[:24]
        record = inspect_node(row, RUN / f'{i:03d}-{short}.log', RUN / f'{i:03d}-{short}.xml')
        path = ROOT / node.split('::')[0]
        record['test_source_sha256'] = expected['test_file_sha256']
        record['test_source_binding'] = file_check(path, expected['test_file_sha256'])
        record['frozen_plan_sha256'] = plan['plan_sha256']
        record['source_sha256'] = plan['source_sha256']
        record['sdk_commit'] = plan['sdk_commit']
        record['container_platform_image_id'] = plan['platform_image_id']
        record['reserved_slots'] = expected['estimated_slots']
        record['node_log_sha256'] = row['log_sha256']
        record['junit_sha256'] = row['junit_sha256']
        record['exit_journal'] = 'PRESENT_VERIFIED'
        record['input_hashes'] = [{'case_id': cid, 'sha256': object_digest(profiles[cid]),
                                   'normalized_sha256': object_digest(validate_case(profiles[cid]).model_dump(mode='json')),
                                   'scope': 'DECLARED_PROFILE_RECONSTRUCTED_FROM_FROZEN_CONFIGURATION_NOT_RUNTIME_IQ'}
                                  for cid in record['case_ids'] if cid in profiles]
        record['new_targeted_evidence'] = [
            {'case_id': item['case_id'], 'run_id': targeted_by_id[item['case_id']]['run_id'],
             'input_sha256': item['normalized_sha256'], 'source_sha256': targeted['source_sha256'],
             'qualification': targeted_by_id[item['case_id']]['qualification'],
             'scope': 'NEW_RUN_DOES_NOT_RESTORE_ORIGINAL_NODE_RAW_EVIDENCE'}
            for item in record['input_hashes']
            if item['case_id'] in targeted_by_id and item['normalized_sha256'] == targeted_by_id[item['case_id']]['input_sha256']
            and targeted['source_sha256'] == plan['source_sha256']]
        if record['test_source_binding'] != 'PRESENT_VERIFIED':
            record['evidence_qualification'] = 'UNQUALIFIED'
        inventory.append(record)
    counts = dict(Counter(x['test_type'] for x in inventory))
    gaps = [x['node_id'] for x in inventory if x['evidence_qualification'] != 'QUALIFIED_HOST_ASSERTION']
    summary = {'run_id': plan['run_id'], 'source_sha256': plan['source_sha256'],
               'frozen_plan_sha256': plan['plan_sha256'], 'node_count': len(inventory),
               'pytest_passed_nodes': sum(x['actual_execution'] == 'PYTEST_PASSED' for x in inventory),
               'node_types': counts, 'host_assertions_qualified': sum(x['evidence_qualification'] == 'QUALIFIED_HOST_ASSERTION' for x in inventory),
               'gpu_case_count': 'NOT_ESTABLISHED', 'gpu_cases_qualified': 'NOT_ASSESSED',
               'gpu_case_gap_nodes': len(gaps),
               'new_separate_qualified_cases': len(targeted['cases']),
               'nodes_with_new_matching_case_evidence': sum(bool(x['new_targeted_evidence']) for x in inventory),
               'qualification': 'BLOCKED_MISSING_ORIGINAL_CASE_EVIDENCE',
               'counting_note': 'One node can contain repeated cases or multiple frames; node reservation is not a dispatch measurement.'}
    OUT.mkdir(parents=True, exist_ok=True)
    for name, obj in [('full_regression_node_inventory.json', inventory),
                      ('full_regression_case_evidence.json', inventory),
                      ('full_regression_qualification.json', summary),
                      ('full_regression_gaps.json', {'scope': 'original 66-node run', 'nodes': gaps})]:
        (OUT / name).write_text(json.dumps(obj, indent=2, ensure_ascii=False) + '\n')
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == '__main__':
    main()
