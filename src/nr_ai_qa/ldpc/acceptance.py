"""Scoped acceptance distinguishes planning from actual GPU qualification."""


def acceptance_status(*, host_pass, gpu_authorized, gpu_complete, gaps, host_implementation_complete=False):
    if any(type(value) is not bool for value in (host_pass, gpu_authorized, gpu_complete, host_implementation_complete)) or type(gaps) is not int or gaps < 0:
        raise ValueError('Invalid acceptance inputs')
    if not host_pass:
        overall = 'HOST_BLOCKED'
    elif not host_implementation_complete:
        overall = 'HOST_IMPLEMENTATION_PARTIAL'
    elif not gpu_authorized:
        overall = 'READY_FOR_GPU_AUTHORIZATION'
    else:
        overall = 'GPU_EVIDENCE_REVIEW_REQUIRED'
    return {'policy': 'LDPC-V1-SCOPED-ACCEPTANCE', 'overall': overall,
            'gpu_coverage': 'REQUIRES_EVIDENCE_REVIEW' if gpu_complete else 'NOT_EXECUTED',
            'unverified_targets': gaps, 'differential': 'NOT_ASSESSED',
            'live_model': 'OPTIONAL_NOT_VERIFIED', 'parity_matrix': 'OUT_OF_SCOPE'}
