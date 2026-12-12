# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from unittest import mock
import json
import os
import sqlite3
import subprocess
import unittest
from test_agent_tools import TemporaryCase
from Df.Harness.Platform.OpenCode.TurnScanner import TurnScanner
from Df.Harness.Receipt.ExecutionReceiptRepository import ExecutionReceiptRepository
from Df.Harness.Receipt.ReceiptEventAdapter import ReceiptEventAdapter
from Df.Harness.Tdd.Evaluator import Evaluator
from Df.Harness.TestRunner.ParallelRunner import ParallelRunner
from Df.Harness.TestRunner.PytestWorkstealRunner import PytestWorkstealRunner
from Df.Harness.TestRunner.SuiteRunner import SuiteRunner
from Df.Harness.lib import hook_opencode_pretool_ops
# 2026-12-12 "Harden live OpenCode self-hosting latency and worker isolation": https://github.com/dmitry-ai/harness/issues/695
class OpenCodeTurnScannerAndRunnerEnvTests(TemporaryCase):
	_HOST_VARS = ('OPENCODE', 'OPENCODE_ACCOUNT', 'OPENCODE_CLIENT', 'OPENCODE_DESKTOP_TEST_ROOT', 'OPENCODE_INSTANCE', 'OPENCODE_SESSION_ID', 'OPENCODE_TERMINAL', 'XDG_CACHE_HOME', 'XDG_CONFIG_HOME', 'XDG_DATA_HOME')
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests._seed_fast_db()`
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_01_turn_scanner_propagates_part_ordinal_as_sub_step_for_same_message_tdd_ordering()`
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_04_pretool_fast_path_follows_steered_turn_boundary_and_resets_after_idle()`
	@staticmethod
	def _init_db(db_path: Path) -> sqlite3.Connection:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
		return conn
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_01_turn_scanner_propagates_part_ordinal_as_sub_step_for_same_message_tdd_ordering()`
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_02_pretool_fast_sqlite_scanner_avoids_turn_scanner_and_preserves_sub_step_and_subagent_isolation()`
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_04_pretool_fast_path_follows_steered_turn_boundary_and_resets_after_idle()`
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_06_pretool_fast_path_degrades_to_empty_events_when_event_builder_raises()`
	@staticmethod
	def _init_repo(repo: Path, *, origin: str | None=None) -> None:
		repo.mkdir(parents=True, exist_ok=True)
		cmds = [('init', '-q'), ('config', 'user.email', 'test@example.com'), ('config', 'user.name', 'Test')]
		if origin:
			cmds.append(('remote', 'add', 'origin', origin))
		for args in cmds:
			subprocess.run(['git', *args], cwd=str(repo), check=True, stdin=subprocess.DEVNULL, timeout=30)
		(repo / 'README.md').write_text('# Demo\n', encoding='utf-8')
		for args in (('add', 'README.md'), ('commit', '-q', '-m', 'init')):
			subprocess.run(['git', *args], cwd=str(repo), check=True, stdin=subprocess.DEVNULL, timeout=30)
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests._seed_fast_db()`
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_01_turn_scanner_propagates_part_ordinal_as_sub_step_for_same_message_tdd_ordering()`
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_04_pretool_fast_path_follows_steered_turn_boundary_and_resets_after_idle()`
	@staticmethod
	def _put_part(conn: sqlite3.Connection, mid: str, sid: str, ordinal: int, name: str, inp: dict, *, meta: dict | None=None, out: str='ok') -> None:
		state = {'input': inp, 'output': out, 'status': 'completed'}
		if None is not meta:
			state['metadata'] = meta
		conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', (mid, sid, ordinal, 'tool', f'c_{mid}_{ordinal}', 1797075002000 + ordinal, 1797075002000 + ordinal, json.dumps({'name': name, 'state': state, 'type': 'tool'})))
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests._seed_fast_db()`
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_01_turn_scanner_propagates_part_ordinal_as_sub_step_for_same_message_tdd_ordering()`
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_04_pretool_fast_path_follows_steered_turn_boundary_and_resets_after_idle()`
	@staticmethod
	def _put_session(conn: sqlite3.Connection, sid: str, directory: str, *, parent_id: str | None=None) -> None:
		mod_s = json.dumps({'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'high'})
		conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,1797075000000,1797075009000,1797075000000,1797075009000,?)', (sid, 'proj1', parent_id, directory, '1', '2.5.1', 'build', mod_s, 'succeeded'))
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_02_pretool_fast_sqlite_scanner_avoids_turn_scanner_and_preserves_sub_step_and_subagent_isolation()`
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_06_pretool_fast_path_degrades_to_empty_events_when_event_builder_raises()`
	def _seed_fast_db(self, db: Path, proj: Path, test_py: Path) -> None:
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Fast1', proj.as_posix())
			self._put_session(conn, 'ses_FastChild', proj.as_posix(), parent_id='ses_Fast1')
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Fast1', 'user', 1, 1797075001000, 1797075001000, json.dumps({'text': 'Work on #42'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a1', 'ses_Fast1', 'assistant', 2, 1797075002000, 1797075002500, json.dumps({'finish': 'tool-calls'})))
			self._put_part(conn, 'a1', 'ses_Fast1', 0, 'write', {'content': test_py.read_text(encoding='utf-8'), 'path': str(test_py)})
			iss_42 = json.dumps({'action': 'create', 'html_url': 'https://github.com/dmitry-ai/demo-fast/issues/42', 'number': 42, 'ok': True, 'repo': 'dmitry-ai/demo-fast', 'state': 'open'})
			self._put_part(conn, 'a1', 'ses_Fast1', 1, 'shell', {'command': 'python df_github_issue.py create --repo dmitry-ai/demo-fast && pytest -x tests/test_f.py', 'workdir': str(proj)}, meta={'exit': 1}, out=f'{iss_42}\nFAILED tests/test_f.py::T::test_x\n1 failed in 0.1s\n')
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('cu1', 'ses_FastChild', 'user', 1, 1797075003000, 1797075003000, json.dumps({'text': 'Child task'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('ca1', 'ses_FastChild', 'assistant', 2, 1797075003100, 1797075003200, json.dumps({'finish': 'tool-calls'})))
			self._put_part(conn, 'ca1', 'ses_FastChild', 0, 'write', {'content': 'x = 1\n', 'path': str(proj / 'child_only.py')})
			iss_999 = json.dumps({'action': 'create', 'html_url': 'https://github.com/dmitry-ai/demo-fast/issues/999', 'number': 999, 'ok': True, 'repo': 'dmitry-ai/demo-fast', 'state': 'open'})
			self._put_part(conn, 'ca1', 'ses_FastChild', 1, 'shell', {'command': 'python df_github_issue.py create --repo dmitry-ai/demo-fast', 'workdir': str(proj)}, meta={'exit': 0}, out=iss_999)
			conn.commit()
		finally:
			conn.close()
	# @used-by :mod:`unittest`
	def test_01_turn_scanner_propagates_part_ordinal_as_sub_step_for_same_message_tdd_ordering(self):
		proj = (self.root / 'ord_repo').resolve()
		self._init_repo(proj)
		test_py, app_py = (proj / 'tests/test_sample.py', proj / 'app.py')
		test_py.parent.mkdir(parents=True)
		test_src = 'import unittest\nclass S(unittest.TestCase):\n\tdef test_v(self):\n\t\tself.assertEqual(1, 1)\n'
		app_src = 'def val():\n\treturn 1\n'
		test_py.write_text(test_src, encoding='utf-8')
		app_py.write_text(app_src, encoding='utf-8')
		db = self.root / 'opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Ord1', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Ord1', 'user', 1, 1797075001000, 1797075001000, json.dumps({'text': 'Implement app'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a1', 'ses_Ord1', 'assistant', 2, 1797075002000, 1797075002500, json.dumps({'finish': 'tool-calls'})))
			self._put_part(conn, 'a1', 'ses_Ord1', 0, 'write', {'content': test_src, 'path': str(test_py)})
			self._put_part(conn, 'a1', 'ses_Ord1', 1, 'shell', {'command': 'pytest -x tests/test_sample.py', 'workdir': str(proj)}, meta={'exit': 1}, out='FAILED tests/test_sample.py::S::test_v\n1 failed in 0.1s\n')
			self._put_part(conn, 'a1', 'ses_Ord1', 2, 'write', {'content': app_src, 'path': str(app_py)})
			self._put_part(conn, 'a1', 'ses_Ord1', 3, 'shell', {'command': 'pytest -x', 'workdir': str(proj)}, meta={'exit': 0}, out='1 passed in 0.1s\n')
			conn.commit()
		finally:
			conn.close()
		evs = TurnScanner(proj, 'ses_Ord1', backend=db).scan()['turns'][-1]['tdd_events']
		self.assertEqual([0, 1, 2, 3], [e.get('sub_step') for e in evs])
		ev_res = Evaluator(evs, project_root=proj).evaluate()
		self.assertTrue(ev_res['verified'], ev_res)
	# @used-by :mod:`unittest`
	def test_02_pretool_fast_sqlite_scanner_avoids_turn_scanner_and_preserves_sub_step_and_subagent_isolation(self):
		proj = (self.root / 'fast_repo').resolve()
		self._init_repo(proj, origin='https://github.com/dmitry-ai/demo-fast.git')
		test_py = proj / 'tests/test_f.py'
		test_py.parent.mkdir(parents=True)
		test_py.write_text('import unittest\nclass T(unittest.TestCase):\n\tdef test_x(self):\n\t\tself.assertEqual(1, 2)\n', encoding='utf-8')
		db = self.root / 'custom/fast.sqlite'
		self._seed_fast_db(db, proj, test_py)
		wt_cwd = proj / '\ua616/data/worktrees/wt-fast'
		wt_cwd.mkdir(parents=True)
		pay = {'conversationId': 'ses_Fast1', 'cwd': str(wt_cwd), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_Fast1'}
		with mock.patch('Df.Harness.Platform.OpenCode.TurnScanner.TurnScanner', side_effect=AssertionError('PreToolUse must not invoke full TurnScanner.scan()')):
			if_evs, reqs, root_p = hook_opencode_pretool_ops.dfh_oc_extract_issue_first_events(pay, cwd=wt_cwd)
			tdd_evs = hook_opencode_pretool_ops.dfh_oc_extract_tdd_events(pay, proj)
		self.assertIsNone(root_p)
		self.assertTrue(any(('#42' in str(rq.get('text') or '') for rq in reqs)), reqs)
		iss_nums = [e.get('number') for e in if_evs if 'issue_action' == e.get('kind')]
		self.assertEqual([42], iss_nums)
		self.assertEqual([0, 1], [e.get('sub_step') for e in tdd_evs])
		self.assertFalse(any(('child_only.py' in str(e.get('path') or '') for e in tdd_evs)))
		tdd_eval = Evaluator(tdd_evs, require_final_full_green=False, project_root=proj).evaluate()
		self.assertTrue(any(('RED_VERIFIED' == st.get('state') for st in tdd_eval['scopes'].values())), tdd_eval)
		bad_db = self.root / 'corrupt.db'
		bad_db.write_bytes(b'not-a-valid-sqlite-database')
		bad_pay = {'conversationId': 'ses_Fast1', 'cwd': str(proj), 'dbPath': str(bad_db), 'platform': 'opencode', 'sessionId': 'ses_Fast1'}
		with mock.patch.object(ReceiptEventAdapter, 'load_issue_receipts', side_effect=AssertionError('corrupt db must not load receipts')), mock.patch.object(ReceiptEventAdapter, 'load_tdd_receipts', side_effect=AssertionError('corrupt db must not load receipts')):
			self.assertEqual(([], [], None), hook_opencode_pretool_ops.dfh_oc_extract_issue_first_events(bad_pay, cwd=proj))
			self.assertEqual([], hook_opencode_pretool_ops.dfh_oc_extract_tdd_events(bad_pay, proj))
	# @used-by :mod:`unittest`
	def test_03_test_runners_strip_opencode_and_xdg_host_env_vars_in_workers(self):
		tdir = (self.root / 'env_tests').resolve()
		tdir.mkdir(parents=True)
		probe = tdir / 'test_probe_env.py'
		vars_lit = repr(self._HOST_VARS)
		probe.write_text(f'import os, unittest\nclass P(unittest.TestCase):\n\tdef test_clean_env(self):\n\t\tbad = [k for k in {vars_lit} if k in os.environ]\n\t\tself.assertEqual([], bad)\n', encoding='utf-8')
		leaked = {k: f'leaked_{k}' for k in self._HOST_VARS}
		captured: dict[str, dict] = {}
		# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_03_test_runners_strip_opencode_and_xdg_host_env_vars_in_workers()`
		def _fake_popen(*_args, **kwargs):
			captured['env'] = dict(kwargs.get('env') or {})
			kwargs['stdout'].write(b'1 passed in 0.01s\n')
			kwargs['stdout'].flush()
			return mock.Mock(returncode=0, wait=mock.Mock(return_value=0))
		with mock.patch.dict(os.environ, leaked, clear=False), ExecutionReceiptRepository.suppress_context():
			p_res = ParallelRunner(tdir, workers=1, failfast=True, runner='unittest', emit_receipt=False).run()
			s_res = SuiteRunner(tdir, workers=1, failfast=True, runner='unittest').run()
			with mock.patch('Df.Harness.TestRunner.PytestWorkstealRunner.subprocess.Popen', side_effect=_fake_popen):
				w_res = PytestWorkstealRunner(tdir, [probe], workers=1, failfast=True).run()
			self.assertEqual('leaked_OPENCODE_SESSION_ID', os.environ.get('OPENCODE_SESSION_ID'))
		self.assertTrue(p_res['ok'], p_res)
		self.assertTrue(s_res['ok'], s_res)
		self.assertTrue(w_res['ok'], w_res)
		self.assertEqual([], [k for k in self._HOST_VARS if k in captured.get('env', {})])
	# @used-by :meth:`OpenCodeTurnScannerAndRunnerEnvTests.test_04_pretool_fast_path_follows_steered_turn_boundary_and_resets_after_idle()`
	@staticmethod
	def _put_msg(conn: sqlite3.Connection, mid: str, sid: str, mtype: str, seq: int, data: dict) -> None:
		conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', (mid, sid, mtype, seq, 1797075000000 + seq * 1000, 1797075000000 + seq * 1000, json.dumps(data)))
	# @used-by :mod:`unittest`
	def test_04_pretool_fast_path_follows_steered_turn_boundary_and_resets_after_idle(self):
		proj = (self.root / 'steer_repo').resolve()
		self._init_repo(proj, origin='https://github.com/dmitry-ai/demo-fast.git')
		test_py = proj / 'tests/test_s.py'
		test_py.parent.mkdir(parents=True)
		test_src = 'import unittest\nclass T(unittest.TestCase):\n\tdef test_x(self):\n\t\tself.assertEqual(1, 2)\n'
		test_py.write_text(test_src, encoding='utf-8')
		db = self.root / 'steer.sqlite'
		conn = self._init_db(db)
		try:
			for sid in ('ses_Steer', 'ses_Idle'):
				self._put_session(conn, sid, proj.as_posix())
				self._put_msg(conn, 'u1' + sid, sid, 'user', 1, {'text': 'First request #42'})
				self._put_msg(conn, 'a1' + sid, sid, 'assistant', 2, {'finish': 'tool-calls'})
				self._put_part(conn, 'a1' + sid, sid, 0, 'write', {'content': test_src, 'path': str(test_py)})
			self._put_msg(conn, 'u2ses_Steer', 'ses_Steer', 'user', 3, {'text': 'Steering note'})
			self._put_msg(conn, 'a2ses_Steer', 'ses_Steer', 'assistant', 4, {'finish': 'tool-calls'})
			self._put_part(conn, 'a2ses_Steer', 'ses_Steer', 0, 'shell', {'command': 'pytest -x tests/test_s.py', 'workdir': str(proj)}, meta={'exit': 1}, out='FAILED tests/test_s.py::T::test_x\n1 failed in 0.1s\n')
			self._put_msg(conn, 'i2ses_Idle', 'ses_Idle', 'idle', 3, {'outcome': 'succeeded'})
			self._put_msg(conn, 'u2ses_Idle', 'ses_Idle', 'user', 4, {'text': 'Second request after idle'})
			self._put_msg(conn, 'a2ses_Idle', 'ses_Idle', 'assistant', 5, {'finish': 'tool-calls'})
			self._put_part(conn, 'a2ses_Idle', 'ses_Idle', 0, 'shell', {'command': 'pytest -x tests/test_s.py', 'workdir': str(proj)}, meta={'exit': 1}, out='FAILED tests/test_s.py::T::test_x\n1 failed in 0.1s\n')
			conn.commit()
		finally:
			conn.close()
		pay = {'dbPath': str(db), 'platform': 'opencode'}
		steer = hook_opencode_pretool_ops.dfh_oc_extract_tdd_events({**pay, 'conversationId': 'ses_Steer', 'sessionId': 'ses_Steer'}, proj)
		self.assertEqual([2, 4], sorted({e.get('step') for e in steer}), steer)
		_, steer_reqs, _ = hook_opencode_pretool_ops.dfh_oc_extract_issue_first_events({**pay, 'conversationId': 'ses_Steer', 'sessionId': 'ses_Steer'}, cwd=proj)
		self.assertEqual(['First request #42', 'Steering note'], [r.get('text') for r in steer_reqs])
		idle = hook_opencode_pretool_ops.dfh_oc_extract_tdd_events({**pay, 'conversationId': 'ses_Idle', 'sessionId': 'ses_Idle'}, proj)
		self.assertEqual([5], sorted({e.get('step') for e in idle}), idle)
	# @used-by :mod:`unittest`
	def test_05_strip_host_env_keeps_xdg_variables_when_no_opencode_markers_present(self):
		plain = {'PATH': 'p', 'XDG_CONFIG_HOME': '/x', 'XDG_DATA_HOME': '/d'}
		self.assertEqual(plain, PytestWorkstealRunner.strip_host_env(plain))
		self.assertEqual({'PATH': 'p'}, PytestWorkstealRunner.strip_host_env({**plain, 'OPENCODE_SESSION_ID': 's'}))
	# @used-by :mod:`unittest`
	def test_06_pretool_fast_path_degrades_to_empty_events_when_event_builder_raises(self):
		proj = (self.root / 'boom_repo').resolve()
		self._init_repo(proj, origin='https://github.com/dmitry-ai/demo-fast.git')
		test_py = proj / 'tests/test_f.py'
		test_py.parent.mkdir(parents=True)
		test_py.write_text('x = 1\n', encoding='utf-8')
		db = self.root / 'boom.sqlite'
		self._seed_fast_db(db, proj, test_py)
		pay = {'conversationId': 'ses_Fast1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_Fast1'}
		with mock.patch('Df.Harness.Issue.IssueFirstPreToolEvaluator.IssueFirstPreToolEvaluator.build_code_write_event', side_effect=RuntimeError('malformed part')), mock.patch('agent_tools.tdd.events.record_tdd_tool_write_event', side_effect=RuntimeError('malformed part')):
			self.assertEqual([], hook_opencode_pretool_ops.dfh_oc_extract_issue_first_events(pay, cwd=proj)[0])
			self.assertEqual([], hook_opencode_pretool_ops.dfh_oc_extract_tdd_events(pay, proj))
if '__main__' == __name__:
	unittest.main()
