# 2026-12-13 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from unittest import mock
import json
import os
import sqlite3
import subprocess
import sys
import unittest
from test_agent_tools import TemporaryCase
import check_pre_invocation
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
# 2026-12-13 "Add stdlib OpenCode fast-exit to PreInvocation hook": https://github.com/dmitry-ai/harness/issues/697
class OpenCodePreInvocationFastExitTests(TemporaryCase):
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_01_fast_exit_covers_primary_and_child_without_heavy_imports()`
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_02_fast_exit_covers_handoff_and_never_resurrects_delivered()`
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_03_fast_exit_fails_closed_on_abandoned_uncovered_corrupt_and_overlay()`
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_04_subprocess_importtime_stays_within_stdlib_budget_for_opencode()`
	@staticmethod
	def _init_db(db_path: Path) -> sqlite3.Connection:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		return conn
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_01_fast_exit_covers_primary_and_child_without_heavy_imports()`
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_02_fast_exit_covers_handoff_and_never_resurrects_delivered()`
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_03_fast_exit_fails_closed_on_abandoned_uncovered_corrupt_and_overlay()`
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_04_subprocess_importtime_stays_within_stdlib_budget_for_opencode()`
	@staticmethod
	def _put_session(conn: sqlite3.Connection, sid: str, directory: str, *, parent_id: str | None=None) -> None:
		conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,100,200,100,200,?)', (sid, 'p1', parent_id, directory, '1', '2.5.1', 'build', '{}', 'succeeded'))
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_01_fast_exit_covers_primary_and_child_without_heavy_imports()`
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_02_fast_exit_covers_handoff_and_never_resurrects_delivered()`
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_03_fast_exit_fails_closed_on_abandoned_uncovered_corrupt_and_overlay()`
	# @used-by :meth:`OpenCodePreInvocationFastExitTests.test_04_subprocess_importtime_stays_within_stdlib_budget_for_opencode()`
	@staticmethod
	def _write_turn(turns_dir: Path, backend: Path, sid: str, step: int, status: str, *, handed_off_to: dict | None=None) -> str:
		tk = dfh_expected_turn_key(backend, sid, step, platform='opencode')
		doc = {'conversation_id': sid, 'key': tk, 'native_backend': str(backend), 'native_start_step': step, 'native_turn_id': f'oc-{sid}-{step}', 'platform': 'opencode', 'status': status}
		if None is not handed_off_to:
			doc['handed_off_to'] = handed_off_to
		(turns_dir / f'{tk}.json').write_text(json.dumps(doc), encoding='utf-8')
		return tk
	# @used-by :mod:`unittest`
	def test_01_fast_exit_covers_primary_and_child_without_heavy_imports(self):
		proj = (self.root / 'proj_fast').resolve()
		t_dir = proj / '\ua616/data/turns'
		t_dir.mkdir(parents=True)
		db = (self.root / 'OpenCode-A6/data/opencode/opencode.db').resolve()
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_FastPrim01', proj.as_posix())
			self._put_session(conn, 'ses_FastChild01', proj.as_posix(), parent_id='ses_FastPrim01')
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_FastPrim01', 'user', 5, 100, 100, json.dumps({'text': 'Run'})))
			conn.commit()
		finally:
			conn.close()
		tk = self._write_turn(t_dir, db.parent, 'ses_FastPrim01', 5, 'open')
		pay = {'conversationId': 'ses_fastprim01', 'cwd': str(proj), 'dbPath': str(db), 'instance': 'A6.O', 'platform': 'opencode', 'sessionId': 'ses_fastprim01'}
		with mock.patch.object(check_pre_invocation, '_lazy_begin', side_effect=AssertionError('fast-exit must not fall through to PreInvocationGate')):
			self.assertEqual({}, check_pre_invocation._try_fast_exit(pay))
			self.assertEqual({}, check_pre_invocation.evaluate_pre_invocation_payload(pay))
		ptr = ActiveTurnPointer.read(t_dir, 'ses_FastPrim01')
		self.assertIsNotNone(ptr)
		self.assertEqual('opencode', ptr['platform'])
		self.assertEqual('ses_FastPrim01', ptr['session_id'])
		self.assertEqual(str(db), ptr['db_path'])
		self.assertEqual(tk, ptr['turn_key'])
		child_pay = {**pay, 'conversationId': 'ses_FastChild01', 'sessionId': 'ses_FastChild01'}
		self.assertEqual({}, check_pre_invocation._try_fast_exit(child_pay))
		child_ptr = ActiveTurnPointer.read(t_dir, 'ses_FastChild01')
		self.assertIsNotNone(child_ptr)
		self.assertEqual('child', child_ptr['role'])
	# @used-by :mod:`unittest`
	def test_02_fast_exit_covers_handoff_and_never_resurrects_delivered(self):
		proj = (self.root / 'proj_hand').resolve()
		daily = (self.root / 'daily_hand').resolve()
		t_dir, d_dir = (proj / '\ua616/data/turns', daily / '\ua616/data/turns')
		t_dir.mkdir(parents=True)
		d_dir.mkdir(parents=True)
		db = (self.root / 'OpenCode-A6/data/opencode/opencode.db').resolve()
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_FastDel01', proj.as_posix())
			self._put_session(conn, 'ses_FastHand01', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_FastDel01', 'user', 5, 100, 100, json.dumps({'text': 'Run'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u2', 'ses_FastHand01', 'user', 2, 100, 100, json.dumps({'text': '/upwork-init'})))
			conn.commit()
		finally:
			conn.close()
		self._write_turn(t_dir, db.parent, 'ses_FastDel01', 5, 'delivered')
		del_pay = {'conversationId': 'ses_FastDel01', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_FastDel01'}
		self.assertEqual({}, check_pre_invocation._try_fast_exit(del_pay))
		self.assertIsNone(ActiveTurnPointer.read(t_dir, 'ses_FastDel01'))
		self._write_turn(t_dir, db.parent, 'ses_FastHand01', 2, 'handed_off', handed_off_to={'project_root': str(daily)})
		self._write_turn(d_dir, db.parent, 'ses_FastHand01', 2, 'open')
		hand_pay = {'conversationId': 'ses_FastHand01', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_FastHand01'}
		self.assertEqual({}, check_pre_invocation._try_fast_exit(hand_pay))
		self.assertEqual(str(daily), ActiveTurnPointer.read(t_dir, 'ses_FastHand01')['handoff_target_root'])
		self.assertEqual(str(daily), ActiveTurnPointer.read(d_dir, 'ses_FastHand01')['canon_root'])
	# @used-by :mod:`unittest`
	def test_03_fast_exit_fails_closed_on_abandoned_uncovered_corrupt_and_overlay(self):
		proj = (self.root / 'proj_fail').resolve()
		t_dir = proj / '\ua616/data/turns'
		t_dir.mkdir(parents=True)
		db = (self.root / 'OpenCode-A6/data/opencode/opencode.db').resolve()
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Fail01', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Fail01', 'user', 3, 100, 100, json.dumps({'text': 'Run'})))
			conn.commit()
		finally:
			conn.close()
		pay = {'conversationId': 'ses_Fail01', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_Fail01'}
		self.assertIsNone(check_pre_invocation._try_fast_exit(pay))
		self._write_turn(t_dir, db.parent, 'ses_Fail01', 3, 'abandoned')
		self.assertIsNone(check_pre_invocation._try_fast_exit(pay))
		self._write_turn(t_dir, db.parent, 'ses_Fail01', 3, 'open')
		self.assertEqual({}, check_pre_invocation._try_fast_exit(pay))
		(proj / '.agents').mkdir()
		(proj / '.agents/paths.json').write_text(json.dumps({'paths': {'turns_dir': str(self.root / 'custom_turns')}}), encoding='utf-8')
		self.assertIsNone(check_pre_invocation._try_fast_exit(pay))
		(proj / '.agents/paths.json').unlink()
		bad_db = self.root / 'corrupt.db'
		bad_db.write_bytes(b'not-sqlite')
		self.assertIsNone(check_pre_invocation._try_fast_exit({**pay, 'dbPath': str(bad_db)}))
	# @used-by :mod:`unittest`
	def test_04_subprocess_importtime_stays_within_stdlib_budget_for_opencode(self):
		proj = (self.root / 'proj_budget').resolve()
		t_dir = proj / '\ua616/data/turns'
		t_dir.mkdir(parents=True)
		db = (self.root / 'OpenCode-A6/data/opencode/opencode.db').resolve()
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Budget01', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Budget01', 'user', 1, 100, 100, json.dumps({'text': 'Run'})))
			conn.commit()
		finally:
			conn.close()
		self._write_turn(t_dir, db.parent, 'ses_Budget01', 1, 'open')
		pay = {'conversationId': 'ses_Budget01', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_Budget01'}
		script = Path(check_pre_invocation.__file__).resolve()
		env = {k: v for k, v in os.environ.items() if 'HARNESS_PATHS_FILE' != k}
		proc = subprocess.run([sys.executable, '-I', '-X', 'importtime', str(script)], input=json.dumps(pay), text=True, capture_output=True, env=env, check=False, timeout=15)
		self.assertEqual(0, proc.returncode, proc.stderr)
		self.assertEqual({}, json.loads(proc.stdout or '{}'))
		mods = HookStartupBudgetSpecification.parse_importtime(proc.stderr)
		self.assertEqual([], HookStartupBudgetSpecification.evaluate_importtime('check_pre_invocation.py', mods), mods)
if '__main__' == __name__:
	unittest.main()