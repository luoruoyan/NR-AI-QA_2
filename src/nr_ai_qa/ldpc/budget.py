"""Persistent conservative GPU dispatch reservations; an unknown attempt still costs slots."""
import re
import sqlite3
from pathlib import Path


class BudgetLedger:
    def __init__(self, path, run_id, max_slots):
        if not isinstance(run_id, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,63}', run_id):
            raise ValueError('Invalid run ID')
        if type(max_slots) is not int or not 1 <= max_slots <= 200:
            raise ValueError('GPU budget outside authorized scope')
        self.path = Path(path)
        self.run_id = run_id
        with self._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('CREATE TABLE IF NOT EXISTS budget (run_id TEXT PRIMARY KEY, max_slots INTEGER NOT NULL)')
            db.execute('CREATE TABLE IF NOT EXISTS attempts (attempt_id TEXT PRIMARY KEY, run_id TEXT NOT NULL, '
                       'case_id TEXT NOT NULL, plan_sha256 TEXT NOT NULL, slots INTEGER NOT NULL, '
                       'input_sha256 TEXT NOT NULL, repetition_index INTEGER NOT NULL, status TEXT NOT NULL, '
                       'UNIQUE(run_id,case_id,plan_sha256,input_sha256,repetition_index))')
            columns = [row[1] for row in db.execute('PRAGMA table_info(attempts)').fetchall()]
            if columns != ['attempt_id', 'run_id', 'case_id', 'plan_sha256', 'slots',
                           'input_sha256', 'repetition_index', 'status']:
                raise ValueError('Budget ledger schema mismatch; manual review required')
            existing = db.execute('SELECT run_id,max_slots FROM budget').fetchall()
            if existing and existing != [(run_id, max_slots)]:
                raise ValueError('Ledger run or budget mismatch')
            db.execute('INSERT OR IGNORE INTO budget VALUES (?,?)', (run_id, max_slots))

    def _connect(self):
        return sqlite3.connect(str(self.path), timeout=30)

    def reserve(self, attempt_id, case_id, plan_sha256, slots, input_sha256, repetition_index):
        self.reserve_batch([(attempt_id, case_id, plan_sha256, slots, input_sha256, repetition_index)])

    def reserve_batch(self, entries):
        if not isinstance(entries, list) or not entries:
            raise ValueError('Empty reservation')
        for attempt_id, case_id, plan_sha256, slots, input_sha256, repetition_index in entries:
            if any(not isinstance(x, str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9_-]{0,127}', x)
                   for x in (attempt_id, case_id)):
                raise ValueError('Invalid attempt or case ID')
            if not isinstance(plan_sha256, str) or not re.fullmatch(r'[a-f0-9]{64}', plan_sha256):
                raise ValueError('Invalid plan hash')
            if type(slots) is not int or slots < 1:
                raise ValueError('Invalid slot reservation')
            if not isinstance(input_sha256, str) or not re.fullmatch(r'[a-f0-9]{64}', input_sha256):
                raise ValueError('Invalid input hash')
            if type(repetition_index) is not int or repetition_index < 0:
                raise ValueError('Invalid repetition index')
        with self._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            maximum = db.execute('SELECT max_slots FROM budget WHERE run_id=?', (self.run_id,)).fetchone()[0]
            used = db.execute('SELECT COALESCE(SUM(slots),0) FROM attempts WHERE run_id=?', (self.run_id,)).fetchone()[0]
            if used + sum(x[3] for x in entries) > maximum:
                raise ValueError('GPU budget exhausted')
            try:
                db.executemany('INSERT INTO attempts VALUES (?,?,?,?,?,?,?,?)',
                               [(attempt_id, self.run_id, case_id, plan_sha256, slots, input_sha256, repetition_index, 'RESERVED')
                                for attempt_id, case_id, plan_sha256, slots, input_sha256, repetition_index in entries])
            except sqlite3.IntegrityError as exc:
                raise ValueError('Duplicate attempt ID') from exc

    def finish(self, attempt_id, status):
        if status not in {'EXECUTED', 'FAILED', 'UNKNOWN'}:
            raise ValueError('Invalid attempt status')
        with self._connect() as db:
            db.execute('BEGIN IMMEDIATE')
            result = db.execute("UPDATE attempts SET status=? WHERE run_id=? AND attempt_id=? AND status='RESERVED'",
                                (status, self.run_id, attempt_id))
            if result.rowcount != 1:
                raise ValueError('Attempt missing or already finalized')

    def snapshot(self):
        with self._connect() as db:
            maximum = db.execute('SELECT max_slots FROM budget WHERE run_id=?', (self.run_id,)).fetchone()[0]
            rows = db.execute('SELECT attempt_id,case_id,plan_sha256,slots,input_sha256,repetition_index,status FROM attempts '
                              'WHERE run_id=? ORDER BY attempt_id', (self.run_id,)).fetchall()
        return {'run_id': self.run_id, 'max_slots': maximum, 'used_slots': sum(x[3] for x in rows),
                'remaining_slots': maximum - sum(x[3] for x in rows),
                'attempts': [dict(zip(('attempt_id','case_id','plan_sha256','slots','input_sha256','repetition_index','status'), x)) for x in rows]}
