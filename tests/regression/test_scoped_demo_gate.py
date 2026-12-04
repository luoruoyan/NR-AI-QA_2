from scripts.scoped_demo_gate import scoped_verdict


def test_scoped_gate_pass_does_not_imply_product_change_qualification():
    rows = [{'case_id': cid, 'status': 'PASS', 'oracle_qualified': True, 'evidence_qualified': True}
            for cid in ('P01-GOLDEN', 'P04-DMRS', 'P04-SISO')]
    result = scoped_verdict(rows)
    assert result == {'current': 'PASS', 'differential': 'NO_BASELINE', 'change_qualification': 'NOT_ASSESSED'}


def test_scoped_gate_blocks_missing_mandatory_case():
    rows = [{'case_id': 'P01-GOLDEN', 'status': 'PASS', 'oracle_qualified': True, 'evidence_qualified': True}]
    assert scoped_verdict(rows)['current'] == 'BLOCKED'
