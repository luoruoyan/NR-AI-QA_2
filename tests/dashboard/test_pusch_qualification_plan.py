from scripts.run_pusch_qualification import build_plan, reservations


def test_pusch_plan_freezes_registered_cases_and_reserves_probe_and_receiver_paths():
    plan=build_plan()
    assert [x['case_id'] for x in plan['entries']]==['P01-GOLDEN','P02-CONSISTENCY','P04-DMRS','P05-NOISE-FAULT']
    slots=reservations(plan)
    assert sum(x[3] for x in slots)==41
    assert {x[1] for x in slots}=={'P01-GOLDEN','P02-CONSISTENCY','P04-DMRS','P05-NOISE-FAULT','SDK-PROBE'}


def test_projection_only_accepts_registered_targets_present_in_declared_domain():
    from scripts.project_pusch_coverage import registered_targets
    from nr_ai_qa.regression.case_registry import registry
    entry=registry()['P04-DMRS']; case=entry['input']
    assert registered_targets(entry,case,{'DMRS-SCRAMBLING-ID-42'}) == ['DMRS-SCRAMBLING-ID-42']
    assert registered_targets(entry,case,{'invented'}) == []
    bad=dict(case);bad['dmrs_config']=dict(case['dmrs_config'],scrambling_id=41)
    assert registered_targets(entry,bad,{'DMRS-SCRAMBLING-ID-42'}) == []


def test_plan_executor_does_not_require_unrelated_historical_reports(tmp_path):
    from nr_ai_qa.regression.batch_execution import executor_for_frozen_plan
    executor=executor_for_frozen_plan(tmp_path)
    assert executor.root == tmp_path
