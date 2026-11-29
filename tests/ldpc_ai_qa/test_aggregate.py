import os
import subprocess
import sys


def test_duplicate_component_run_rejected_before_reading_files():
    env = dict(os.environ)
    result = subprocess.run([sys.executable, 'scripts/combine_ldpc_evidence.py', '--run-id', 'unit',
                             '--runs', 'duplicate', 'duplicate'], text=True, capture_output=True, env=env)
    assert result.returncode != 0
    assert 'Invalid or duplicate component runs' in result.stderr
