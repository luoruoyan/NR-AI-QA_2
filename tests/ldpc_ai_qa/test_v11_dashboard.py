import json
import hashlib
import pytest
from nr_ai_qa.dashboard.ldpc import load_v11


def test_missing_v11_snapshot_fails_closed(tmp_path):
    with pytest.raises(OSError):
        load_v11(tmp_path)


def test_unverified_or_unknown_status_never_becomes_pass(tmp_path):
    data = {'schema_version':1, 'execution_source':'HOST_AND_HISTORICAL_REPLAY',
            'status':'READY_FOR_GPU_AUTHORIZATION', 'historical_coverage':{'verified':23,'target':25},
            'gaps':[], 'current_gpu':'NOT_EXECUTED'}
    raw=json.dumps(data).encode();(tmp_path/'snapshot.json').write_bytes(raw)
    (tmp_path/'snapshot.sha256').write_text(hashlib.sha256(raw).hexdigest())
    assert load_v11(tmp_path)['current_gpu']=='NOT_EXECUTED'
    data['current_gpu']='PASS';raw=json.dumps(data).encode();(tmp_path/'snapshot.json').write_bytes(raw)
    (tmp_path/'snapshot.sha256').write_text(hashlib.sha256(raw).hexdigest())
    with pytest.raises(ValueError):load_v11(tmp_path)
