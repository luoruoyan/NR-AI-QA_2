import numpy as np
import pytest

from scripts.qualify_pusch_order_diagnostic import compare_scaled_llrs, verify_observation


def test_equal_sign_but_different_magnitude_does_not_imply_exact_scaling():
    actual = np.array([1.0, -2.1], dtype=np.float32)
    out = compare_scaled_llrs(np.array([2.0, -4.0], dtype=np.float32), actual, 0.5)
    assert out['sign_flips'] == 0
    assert out['exact_equal'] is False
    assert out['max_abs_residual'] > 0


def test_payload_error_summary_cannot_be_faked():
    payload = np.array([0], dtype=np.uint8)
    with pytest.raises(ValueError):
        verify_observation(payload, np.array([1], dtype=np.uint8), np.array([0], dtype=np.uint32),
                           {'bit_errors': 0, 'crc': [0]})
