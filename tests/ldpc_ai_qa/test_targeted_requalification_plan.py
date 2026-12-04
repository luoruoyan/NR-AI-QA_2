from scripts.run_targeted_pusch_requalification import build_plan, planned_slots


def test_only_registered_missing_evidence_profiles_are_admitted():
    plan = build_plan()
    assert {x['case_id'] for x in plan['entries']} == {'P01-GOLDEN', 'P04-DMRS', 'P04-SISO'}
    assert planned_slots(plan) == 11
