import pytest
from scripts.run_pusch_llr_replay import build_jobs, validate_jobs


def test_scale_replay_reserves_one_slot_per_fresh_process():
    jobs = build_jobs()
    assert len(jobs) == 9 and sum(x['slots'] for x in jobs) == 9
    assert {x['mode'] for x in jobs} == {'clean', 'biased', 'scaled_clean'}
    validate_jobs(jobs)


def test_scale_replay_rejects_duplicate_jobs():
    jobs = build_jobs()
    with pytest.raises(ValueError):
        validate_jobs(jobs[:-1] + [jobs[0]])
