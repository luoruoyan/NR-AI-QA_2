import json
import pytest
from scripts import budgeted_pusch_diagnostic as diagnostic


def test_tampered_diagnostic_plan_is_rejected_before_reservation(tmp_path,monkeypatch):
    monkeypatch.setattr(diagnostic,'FOLDER',tmp_path)
    (tmp_path/'plan.json').write_text(json.dumps({'plan_sha256':'a'*64,'case':{}}))
    (tmp_path/'case.json').write_text('{}')
    monkeypatch.setattr(diagnostic,'ledger_set',lambda *_:pytest.fail('must not reserve'))
    with pytest.raises(ValueError,match='Plan hash mismatch'):
        diagnostic.execute()


def test_reversal_tampered_plan_is_rejected_before_reservation(tmp_path,monkeypatch):
    from scripts import budgeted_pusch_reversal as reversal
    monkeypatch.setattr(reversal,'FOLDER',tmp_path)
    (tmp_path/'plan.json').write_text(json.dumps({'plan_sha256':'a'*64,'samples':[]}))
    monkeypatch.setattr(reversal,'ledger_set',lambda *_:pytest.fail('must not reserve'))
    with pytest.raises(ValueError,match='Plan hash mismatch'):
        reversal.execute()


def test_bg_tampered_plan_is_rejected_before_reservation(tmp_path,monkeypatch):
    from scripts import budgeted_bg_component as bg
    monkeypatch.setattr(bg,'FOLDER',tmp_path)
    (tmp_path/'plan.json').write_text(json.dumps({'plan_sha256':'a'*64,'boundary_points':[]}))
    monkeypatch.setattr(bg,'ledger_set',lambda *_:pytest.fail('must not reserve'))
    with pytest.raises(ValueError,match='Plan hash mismatch'):
        bg.execute()
