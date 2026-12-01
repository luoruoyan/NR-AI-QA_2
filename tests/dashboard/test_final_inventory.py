from scripts.build_final_inventory import classify_module


def test_scenario_specific_modules_are_not_misreported_as_shared_by_transitive_imports():
    assert classify_module('nr_ai_qa.adapters.pusch_adapter', True, True) == ('PUSCH_ONLY', 'PUSCH')
    assert classify_module('nr_ai_qa.adapters.ldpc_adapter', True, True) == ('LDPC_ONLY', 'LDPC')
    assert classify_module('nr_ai_qa.qa.runner', True, True) == ('SHARED_FRAMEWORK', 'BOTH')
    assert classify_module('nr_ai_qa.dashboard.app', True, True) == ('DASHBOARD', 'BOTH')
