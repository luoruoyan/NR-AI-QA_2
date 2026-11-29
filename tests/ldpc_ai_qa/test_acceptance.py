from nr_ai_qa.ldpc.acceptance import acceptance_status


def test_host_pass_does_not_imply_gpu_qualified():
    state = acceptance_status(host_pass=True, gpu_authorized=False, gpu_complete=False, gaps=2)
    assert state['overall'] == 'HOST_IMPLEMENTATION_PARTIAL'
    assert state['gpu_coverage'] == 'NOT_EXECUTED'
    assert state['differential'] == 'NOT_ASSESSED'


def test_complete_host_work_is_required_before_gpu_authorization_request():
    state = acceptance_status(host_pass=True, host_implementation_complete=True,
                              gpu_authorized=False, gpu_complete=False, gaps=2)
    assert state['overall'] == 'READY_FOR_GPU_AUTHORIZATION'


def test_host_failure_blocks_and_invalid_gap_count_is_rejected():
    import pytest
    assert acceptance_status(host_pass=False, gpu_authorized=False, gpu_complete=False, gaps=2)['overall'] == 'HOST_BLOCKED'
    with pytest.raises(ValueError):
        acceptance_status(host_pass=True, gpu_authorized=False, gpu_complete=False, gaps=-1)
