"""LDPC candidate lifecycle using the existing regression review machinery."""
import json
from pathlib import Path
from nr_ai_qa.qa.runner import ROOT, validate_case
from nr_ai_qa.regression.policy import candidate_digest
from nr_ai_qa.regression.provenance import digest
from nr_ai_qa.regression.selector import approved_candidates
from nr_ai_qa.regression.core_provenance import qualify_core
from nr_ai_qa.ldpc.execution import check_plan, freeze_plan


def make_candidate(case, evidence_ids, evidence_digest, *, evidence_status, kind='BG_BOUNDARY'):
    case = validate_case(case).model_dump(mode='json')
    if kind == 'RV_RATE_MATCHING':
        if case['test_type'] != 'rv' or case['rv'] not in (0, 1, 2, 3):
            raise ValueError('RV candidate must use a registered legal RV case')
        row = {'regression_id': 'LDPC-RV-' + case['case_id'], 'regression_revision': 1,
               'origin_anomaly_id': 'LDPC-STANDALONE-RV', 'classification': 'RV_BEHAVIOR_MONITORING',
               'test_case': case, 'input_sha256': digest(case), 'requirement_ids': ['R-RM'],
               'coverage_obligation_ids': [], 'required_oracle_ids': ['native_geometry', 'rate_matching_bits'],
               'evidence_ids': list(evidence_ids), 'evidence_digest': evidence_digest, 'evidence_status': evidence_status,
               'review_status': 'PENDING_REVIEW', 'change_categories': ['PHY_COMPONENT_CHANGE', 'SDK_API_CHANGE'],
               'affected_modules': ['rate_matching', 'ldpc_decoder'], 'execution_type': 'GPU_EXPERIMENT',
               'applicability_scope': 'Registered input and RV only; no implicit standalone recovery guarantee',
               'expected_verdict_policy': 'STANDALONE_RV_OBSERVATIONAL' if case['rv'] else 'REGISTERED_CASE_POLICY'}
        row['candidate_sha256'] = candidate_digest(row)
        return row
    if kind != 'BG_BOUNDARY':
        raise ValueError('Unsupported regression candidate type')
    if case['case_id'] != 'BG-R067' or case['test_type'] != 'bg_probe':
        raise ValueError('Only the registered component boundary is supported')
    row = {'regression_id': 'LDPC-BG-BOUNDARY', 'regression_revision': 1,
           'origin_anomaly_id': 'BG-R067', 'classification': 'KNOWN_COMPONENT_DISCREPANCY',
           'test_case': case, 'input_sha256': digest(case), 'requirement_ids': ['R-BG', 'R-LDPC'],
           'coverage_obligation_ids': ['RULE-BG'], 'required_oracle_ids': ['native_geometry', 'crc_and_segmentation', 'systematic_bits'],
           'evidence_ids': list(evidence_ids), 'evidence_digest': evidence_digest, 'evidence_status': evidence_status,
           'review_status': 'PENDING_REVIEW', 'change_categories': ['PHY_COMPONENT_CHANGE', 'SDK_API_CHANGE', 'ORACLE_CHANGE'],
           'affected_modules': ['ldpc_base_graph', 'code_block_geometry'], 'execution_type': 'GPU_EXPERIMENT',
           'applicability_scope': 'A=3824, R=0.67 component probe; not a scheduled TB',
           'expected_verdict_policy': 'KNOWN_COMPONENT_DISCREPANCY_OR_HUMAN_REVIEW'}
    row['candidate_sha256'] = candidate_digest(row)
    return row


def select_approved(bank, category):
    oracles = {'native_geometry', 'crc_and_segmentation', 'systematic_bits'}
    accepted = approved_candidates(bank, {'category': category}, oracles)
    return [c for c in accepted if digest(validate_case(c['test_case']).model_dump(mode='json')) == c['input_sha256']]


def freeze_approved(bank, category, identity):
    candidates = select_approved(bank, category)
    if not candidates:
        raise ValueError('No approved candidate')
    return {'candidate_revisions': [{'regression_id': c['regression_id'], 'revision': c['regression_revision'],
                                     'candidate_sha256': c['candidate_sha256']} for c in candidates],
            'plan': freeze_plan(identity, 1, [c['test_case'] for c in candidates])}


def historical_pending(run_root=None):
    root = Path(run_root) if run_root else ROOT / 'reports/ldpc_v1/ldpc-final-20261129-r5'
    def read(path): return json.loads(path.read_text())
    identity = read(root / 'run_identity.json')
    source = read(root / 'source_manifest.json')
    after = read(root / 'source_manifest_after.json')
    plan = read(root / 'round_01_plan.json')
    case = next(c for c in check_plan(plan, plan['identity']) if c['case_id'] == 'BG-R067')
    rows = read(root / 'gpu_results.json')
    row = next(r for r in rows if r['case_id'] == 'BG-R067')
    evidence = ROOT / row['evidence_id']
    if (not evidence.resolve().is_relative_to(root.resolve()) or digest(source) != identity['source_sha256'] or
        source != after or not row['record_valid'] or row['qualification']['status'] != 'KNOWN_COMPONENT_DISCREPANCY' or
        row['result'] != read(evidence) or row['input_sha256'] != digest(case)):
        raise ValueError('Historical component evidence is inconsistent')
    from hashlib import sha256
    evidence_sha = sha256(evidence.read_bytes()).hexdigest()
    if evidence_sha != row['evidence_sha256']:
        raise ValueError('Historical evidence hash mismatch')
    runtime_dir = ROOT / 'reports/investigation' / ('ldpc-runtime-' + identity['run_id'])
    runtime = qualify_core(source, after, [read(root / 'round_01/runtime_loaded.json')],
                           read(runtime_dir / 'image_before.json'), read(runtime_dir / 'image_after.json'),
                           [row['result']['actual_result']['environment']])
    if runtime['status'] != 'CORE_RUNTIME_QUALIFIED':
        raise ValueError('Historical runtime unqualified')
    return make_candidate(case, [row['evidence_id']], evidence_sha, evidence_status='EVIDENCE_QUALIFIED')


def load_bank(review_dir=None):
    """Load the qualified component candidate and a matching human review if present."""
    from nr_ai_qa.regression.review_store import validate_review
    candidate = historical_pending()
    folder = Path(review_dir) if review_dir else ROOT / 'reports/regression_v2/reviews'
    path = folder / f"{candidate['regression_id']}-r{candidate['regression_revision']}.json"
    if path.is_file():
        decision = json.loads(path.read_text())
        validate_review(decision, candidate)
        candidate['review'] = decision
        candidate['review_status'] = decision['decision']
    return [candidate]
