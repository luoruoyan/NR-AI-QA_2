"""LDPC change impact and conservative result comparability."""


def change_plan(bundle, *, synthetic_paths):
    known = {'src/nr_ai_qa/adapters/ldpc_adapter.py': ['R-BG', 'R-SEG', 'R-RM', 'R-CRC'],
             'src/nr_ai_qa/qa/oracle.py': ['R-BG', 'R-SEG', 'R-RM', 'R-CRC']}
    unknown = sorted(set(synthetic_paths) - set(known))
    return {'source': 'SYNTHETIC_CHANGE_SCENARIO', 'paths': synthetic_paths,
            'status': 'IMPACT_REVIEW_REQUIRED' if unknown else 'SCENARIO_PLANNED',
            'unmapped': unknown, 'affected_requirements': sorted({r for p in synthetic_paths for r in known.get(p, [])}),
            'mandatory_cases': ['GOLD-QPSK', 'GOLD-BG1'] if not unknown else []}


def compare_ldpc(before, after):
    if before is None:
        return {'status': 'NO_BASELINE'}
    if not before.get('source_sha256') or not after.get('source_sha256'):
        return {'status': 'INCOMPARABLE', 'reason': 'Source provenance missing'}
    for key in ('source_sha256', 'input_sha256', 'oracle_sha256', 'sdk_commit'):
        if before.get(key) != after.get(key):
            return {'status': 'INCOMPARABLE', 'reason': key + ' differs'}
    return {'status': 'UNCHANGED' if before['result'] == after['result'] else 'BEHAVIOR_CHANGED_REVIEW_REQUIRED'}
