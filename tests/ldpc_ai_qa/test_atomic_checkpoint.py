import json
import pytest
from nr_ai_qa.ldpc.cli import atomic_checkpoint


def test_interrupted_checkpoint_does_not_destroy_previous_state(tmp_path, monkeypatch):
    import nr_ai_qa.ldpc.cli as cli
    path = tmp_path / 'checkpoint.json'
    path.write_text('{"completed":["prior"]}')
    def fail(*args):
        raise OSError('fixture interruption')
    monkeypatch.setattr(cli.os, 'replace', fail)
    with pytest.raises(OSError):
        atomic_checkpoint(path, {'completed':['new']})
    assert json.loads(path.read_text()) == {'completed':['prior']}
    assert not list(tmp_path.glob('.checkpoint-*'))


def test_checkpoint_replacement_is_complete_json(tmp_path):
    path = tmp_path / 'checkpoint.json'
    atomic_checkpoint(path, {'completed':['case1'], 'budget':{'used_slots':1}})
    assert json.loads(path.read_text()) == {'completed':['case1'], 'budget':{'used_slots':1}}
