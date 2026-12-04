import pytest

from scripts.run_pusch_order_diagnostic import build_jobs, validate_jobs


def test_order_and_fresh_process_controls_have_exact_cost():
    jobs = build_jobs([22, 24, 42])
    assert len(jobs) == 9
    assert sum(x['slots'] for x in jobs) == 15
    for index in (22, 24, 42):
        sample = [x for x in jobs if x['index'] == index]
        assert {x['mode'] for x in sample} == {'reverse', 'clean_only', 'biased_only'}
        assert all(x['new_process'] for x in sample)
    validate_jobs(jobs)


def test_duplicate_job_is_rejected():
    jobs = build_jobs([22, 24, 42])
    with pytest.raises(ValueError):
        validate_jobs(jobs + [jobs[0]])
