"""Persistent investigation follow-up records; no execution or approval authority."""
import json
import sqlite3
from pathlib import Path


REJECTIONS={'PROPOSAL_REJECTED_FORMAT','PROPOSAL_REJECTED_EVIDENCE','PROPOSAL_REJECTED_DISCRIMINATION'}
BLOCKED={'EXPERIMENT_BLOCKED','BLOCKED_WITH_FOLLOWUP'}
TRANSITIONS={
    'PROPOSAL_ACCEPTED':{'EXPERIMENT_BLOCKED','EXPERIMENT_READY','BLOCKED_WITH_FOLLOWUP'},
    'EXPERIMENT_BLOCKED':{'EXPERIMENT_READY','BLOCKED_WITH_FOLLOWUP'},
    'BLOCKED_WITH_FOLLOWUP':{'EXPERIMENT_READY'},
    'EXPERIMENT_READY':{'EXPERIMENT_RUNNING','EXPERIMENT_BLOCKED'},
    'EXPERIMENT_RUNNING':{'EVIDENCE_REVIEW','EXPERIMENT_BLOCKED'},
    'EVIDENCE_REVIEW':{'HYPOTHESIS_UPDATED','BLOCKED_WITH_FOLLOWUP'},
    'HYPOTHESIS_UPDATED':{'RESOLVED','INCONCLUSIVE_CLOSED','BLOCKED_WITH_FOLLOWUP'},
}


class FollowupStore:
    def __init__(self, path):
        self.path=Path(path)
        self.path.parent.mkdir(parents=True,exist_ok=True)
        with self._connect() as db:
            db.execute('CREATE TABLE IF NOT EXISTS revisions (investigation_id TEXT NOT NULL, proposal_id TEXT NOT NULL, revision INTEGER NOT NULL, scenario TEXT NOT NULL, status TEXT NOT NULL, reason TEXT NOT NULL, next_action TEXT NOT NULL, PRIMARY KEY(investigation_id,proposal_id,revision))')
            db.execute('CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, investigation_id TEXT NOT NULL, status TEXT NOT NULL, reason TEXT NOT NULL, next_action TEXT NOT NULL, evidence_json TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP)')

    def _connect(self):
        db=sqlite3.connect(str(self.path),timeout=10)
        db.row_factory=sqlite3.Row
        return db

    def record(self, investigation_id, scenario, proposal_id, revision, status, *, reason='', next_action):
        if not all((investigation_id,proposal_id,next_action)) or scenario not in {'PUSCH','LDPC'} or status not in REJECTIONS|{'PROPOSAL_ACCEPTED','OPEN'}:
            raise ValueError('Invalid proposal revision')
        if status in REJECTIONS and not reason:
            raise ValueError('Rejected proposal requires reason')
        with self._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            prior=db.execute('SELECT MAX(revision) FROM revisions WHERE investigation_id=? AND proposal_id=?',(investigation_id,proposal_id)).fetchone()[0]
            if type(revision) is not int or revision!=(1 if prior is None else prior+1):
                raise ValueError('Proposal revision must increment')
            db.execute('INSERT INTO revisions VALUES (?,?,?,?,?,?,?)',(investigation_id,proposal_id,revision,scenario,status,reason,next_action))
            db.execute('INSERT INTO events(investigation_id,status,reason,next_action,evidence_json) VALUES (?,?,?,?,?)',(investigation_id,status,reason,next_action,'[]'))

    def advance(self, investigation_id, status, *, reason='', next_action, evidence):
        if not isinstance(evidence,list) or not all(isinstance(x,str) and x for x in evidence):
            raise ValueError('Invalid evidence references')
        if status not in {'RESOLVED','INCONCLUSIVE_CLOSED'} and not next_action:
            raise ValueError('Unfinished investigation requires next action')
        if status in BLOCKED and not reason:
            raise ValueError('Blocked investigation requires reason')
        with self._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            prior=db.execute('SELECT status FROM events WHERE investigation_id=? ORDER BY id DESC LIMIT 1',(investigation_id,)).fetchone()
            if prior is None or status not in TRANSITIONS.get(prior['status'],set()):
                raise ValueError('Illegal investigation transition')
            if status in {'HYPOTHESIS_UPDATED','RESOLVED','INCONCLUSIVE_CLOSED'}:
                raise ValueError('Qualified evidence integration required before hypothesis update or closure')
            db.execute('INSERT INTO events(investigation_id,status,reason,next_action,evidence_json) VALUES (?,?,?,?,?)',(investigation_id,status,reason,next_action,json.dumps(evidence)))

    def revisions(self, investigation_id):
        with self._connect() as db:
            return [dict(x) for x in db.execute('SELECT * FROM revisions WHERE investigation_id=? ORDER BY revision',(investigation_id,))]

    def list(self, view):
        filters={'UNPROCESSED_REJECTIONS':REJECTIONS,'BLOCKED_INVESTIGATIONS':BLOCKED,
                 'READY_EXPERIMENTS':{'EXPERIMENT_READY'},'COMPLETED_DIAGNOSTICS':{'HYPOTHESIS_UPDATED','RESOLVED','INCONCLUSIVE_CLOSED'},
                 'OPEN_INVESTIGATIONS':REJECTIONS|BLOCKED|{'OPEN','PROPOSAL_ACCEPTED','EXPERIMENT_READY','EXPERIMENT_RUNNING','EVIDENCE_REVIEW'}}
        if view not in filters: raise ValueError('Unknown follow-up view')
        with self._connect() as db:
            rows=db.execute('SELECT * FROM events WHERE id IN (SELECT MAX(id) FROM events GROUP BY investigation_id) ORDER BY id').fetchall()
        return [{'investigation_id':r['investigation_id'],'status':r['status'],'blocking_reason':r['reason'],
                 'next_action':r['next_action'],'evidence':json.loads(r['evidence_json'])} for r in rows if r['status'] in filters[view]]
