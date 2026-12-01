"""GPU slots are reserved before dispatch, including failed and unknown attempts."""
import tempfile
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from nr_ai_qa.ldpc.budget import BudgetLedger


class BudgetLedgerTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / 'ledger.sqlite3'
        self.ledger = BudgetLedger(self.path, 'run', 200)

    def test_budget_survives_restart_and_rejects_duplicate(self):
        self.ledger.reserve('attempt-1', 'case', 'a' * 64, 2, 'f' * 64, 0)
        self.ledger.finish('attempt-1', 'FAILED')
        reopened = BudgetLedger(self.path, 'run', 200)
        self.assertEqual(reopened.snapshot()['remaining_slots'], 198)
        with self.assertRaises(ValueError):
            reopened.reserve('attempt-1', 'case', 'a' * 64, 2, 'f' * 64, 0)

    def test_unknown_attempt_consumes_slot_and_budget_is_immutable(self):
        self.ledger.reserve('attempt', 'case', 'b' * 64, 200, 'f' * 64, 0)
        with self.assertRaises(ValueError):
            self.ledger.reserve('other', 'other', 'b' * 64, 1, 'f' * 64, 0)
        with self.assertRaises(ValueError):
            BudgetLedger(self.path, 'run', 201)

    def test_concurrent_reservations_do_not_exceed_budget(self):
        def reserve(i):
            try:
                BudgetLedger(self.path, 'run', 200).reserve(str(i), str(i), 'c' * 64, 30, 'f' * 64, 0)
                return True
            except ValueError:
                return False
        with ThreadPoolExecutor(max_workers=10) as pool:
            accepted = sum(pool.map(reserve, range(10)))
        self.assertEqual(accepted, 6)
        self.assertEqual(self.ledger.snapshot()['remaining_slots'], 20)

    def test_batch_reservation_is_atomic(self):
        with self.assertRaises(ValueError):
            self.ledger.reserve_batch([('one', 'a', 'd' * 64, 150, 'f' * 64, 0), ('two', 'b', 'd' * 64, 60, 'f' * 64, 0)])
        self.assertEqual(self.ledger.snapshot()['used_slots'], 0)

    def test_duplicate_within_batch_leaves_no_reservations(self):
        with self.assertRaises(ValueError):
            self.ledger.reserve_batch([('one', 'a', 'd' * 64, 1, 'f' * 64, 0), ('one', 'b', 'd' * 64, 1, 'f' * 64, 0)])
        self.assertEqual(self.ledger.snapshot()['used_slots'], 0)

    def test_same_execution_identity_cannot_be_reserved_twice(self):
        self.ledger.reserve('one', 'case', 'a' * 64, 1, 'f' * 64, 0)
        with self.assertRaises(ValueError):
            self.ledger.reserve('two', 'case', 'a' * 64, 1, 'f' * 64, 0)
        self.ledger.reserve('repeat', 'case', 'a' * 64, 1, 'f' * 64, 1)
        self.assertEqual(self.ledger.snapshot()['used_slots'], 2)

    def test_old_ledger_schema_fails_closed(self):
        import sqlite3
        path = Path(self.temp.name) / 'old.sqlite3'
        with sqlite3.connect(path) as db:
            db.execute('CREATE TABLE attempts (attempt_id TEXT PRIMARY KEY, run_id TEXT, case_id TEXT, plan_sha256 TEXT, slots INTEGER, status TEXT)')
        with self.assertRaisesRegex(ValueError, 'schema'):
            BudgetLedger(path, 'old', 200)
