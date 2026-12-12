# 2026-12-12 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from pathlib import Path
from unittest import mock
import json
import sqlite3
import subprocess
import unittest
from test_agent_tools import TemporaryCase
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.HookStartupBudgetSpecification import HookStartupBudgetSpecification
from Df.Harness.Gate.HookWorkspaceLocator import HookWorkspaceLocator
from Df.Harness.Gate.LiteOverrideStore import LiteOverrideStore
from Df.Harness.Gate.TurnBudgetCounter import TurnBudgetCounter
from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
from Df.Harness.Tdd.Enforcement import Enforcement as TddEnforcement
from Df.Harness.lib.hook_pre_invocation_ops import dfh_expected_turn_key
# 2026-12-12 "Support OpenCode sessions in Harness lifecycle and PreToolUse hooks": https://github.com/dmitry-ai/harness/issues/692
class OpenCodePreToolHooksTests(TemporaryCase):
	# @used-by :meth:`OpenCodePreToolHooksTests.test_01_locator_and_active_turn_pointer_opencode_fast_bootstrap_and_case()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_02_gate_enforcement_policy_opencode_turn_binding_and_lite_lease()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_03_turn_telemetry_recorder_opencode_primary_and_child_attribution()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_04_issue_first_pre_tool_opencode_blocks_allows_and_inherits_parent()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_05_tdd_enforcement_pre_tool_opencode_red_first_gate()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
	@staticmethod
	def _init_db(db_path: Path) -> sqlite3.Connection:
		db_path.parent.mkdir(parents=True, exist_ok=True)
		conn = sqlite3.connect(db_path)
		conn.execute('CREATE TABLE session_v2 (id TEXT PRIMARY KEY, project_id TEXT, parent_id TEXT, directory TEXT, title TEXT, version TEXT, agent TEXT, model TEXT, tokens_input INTEGER DEFAULT 0, tokens_output INTEGER DEFAULT 0, tokens_reasoning INTEGER DEFAULT 0, tokens_cache_read INTEGER DEFAULT 0, tokens_cache_write INTEGER DEFAULT 0, time_created INTEGER, time_updated INTEGER, time_busy INTEGER, time_idle INTEGER, idle_outcome TEXT)')
		conn.execute('CREATE TABLE session_message (id TEXT PRIMARY KEY, session_id TEXT, type TEXT, seq INTEGER, time_created INTEGER, time_updated INTEGER, data TEXT)')
		conn.execute('CREATE TABLE session_part (message_id TEXT, session_id TEXT, ordinal INTEGER, type TEXT, call_id TEXT, time_created INTEGER, time_updated INTEGER, data TEXT, PRIMARY KEY (message_id, ordinal))')
		conn.execute('CREATE TABLE job (id TEXT PRIMARY KEY, session_id TEXT, kind TEXT, status TEXT)')
		return conn
	# @used-by :meth:`OpenCodePreToolHooksTests.test_01_locator_and_active_turn_pointer_opencode_fast_bootstrap_and_case()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_02_gate_enforcement_policy_opencode_turn_binding_and_lite_lease()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_03_turn_telemetry_recorder_opencode_primary_and_child_attribution()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_04_issue_first_pre_tool_opencode_blocks_allows_and_inherits_parent()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_05_tdd_enforcement_pre_tool_opencode_red_first_gate()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
	@staticmethod
	def _put_session(conn: sqlite3.Connection, sid: str, directory: str, *, parent_id: str | None=None) -> None:
		mod_s = json.dumps({'id': 'gemini-4-neon', 'providerID': 'google-ai-plan', 'variant': 'high'})
		conn.execute('INSERT INTO session_v2 VALUES (?,?,?,?,?,?,?,?,0,0,0,0,0,100,200,100,200,?)', (sid, 'proj1', parent_id, directory, '1', '2.5.1', 'build', mod_s, 'succeeded'))
	# @used-by :meth:`OpenCodePreToolHooksTests.test_04_issue_first_pre_tool_opencode_blocks_allows_and_inherits_parent()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_05_tdd_enforcement_pre_tool_opencode_red_first_gate()`
	# @used-by :meth:`OpenCodePreToolHooksTests.test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath()`
	@staticmethod
	def _init_github_repo(repo: Path) -> None:
		repo.mkdir(parents=True, exist_ok=True)
		for args in (('init', '-q'), ('config', 'user.email', 'test@example.com'), ('config', 'user.name', 'Test'), ('remote', 'add', 'origin', 'https://github.com/dmitry-ai/demo-oc.git')):
			subprocess.run(['git', *args], cwd=str(repo), check=True, stdin=subprocess.DEVNULL, timeout=30)
		(repo / 'README.md').write_text('# Demo\n', encoding='utf-8')
		for args in (('add', 'README.md'), ('commit', '-q', '-m', 'init')):
			subprocess.run(['git', *args], cwd=str(repo), check=True, stdin=subprocess.DEVNULL, timeout=30)
	# @used-by :mod:`unittest`
	def test_01_locator_and_active_turn_pointer_opencode_fast_bootstrap_and_case(self):
		proj = (self.root / 'oc_ptr').resolve()
		turns_dir = proj / '\ua616/data/turns'
		turns_dir.mkdir(parents=True)
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_MixCase1', proj.as_posix())
			self._put_session(conn, 'ses_SubChild1', proj.as_posix(), parent_id='ses_MixCase1')
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_MixCase1', 'user', 1, 100, 100, json.dumps({'text': 'Run checks'})))
			conn.commit()
		finally:
			conn.close()
		pay = {'conversationId': 'ses_MixCase1', 'cwd': str(proj), 'dbPath': str(db), 'instance': 'A6.O', 'platform': 'opencode', 'sessionId': 'ses_MixCase1'}
		cid, raw_root, t_path = HookWorkspaceLocator.extract_payload_context(pay)
		self.assertEqual(cid, 'ses_MixCase1')
		self.assertEqual(raw_root, proj)
		self.assertIsNone(t_path)
		tk = dfh_expected_turn_key(db.parent, 'ses_MixCase1', 1, platform='opencode')
		(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': 'ses_MixCase1', 'key': tk, 'native_backend': str(db.parent.resolve()), 'native_start_step': 1, 'native_turn_id': 'oc-ses_MixCase1-1', 'platform': 'opencode', 'status': 'open'}), encoding='utf-8')
		boot = ActiveTurnPointer.resolve_turn_context(pay)
		self.assertIsNotNone(boot)
		self.assertEqual(boot['turn_key'], tk)
		self.assertEqual(boot['session_id'], 'ses_MixCase1')
		self.assertEqual(boot['turn_id'], 'oc-ses_MixCase1-1')
		self.assertIsNone(boot['log_file'])
		ptr = ActiveTurnPointer.read(turns_dir, 'ses_MixCase1')
		self.assertIsNotNone(ptr)
		self.assertEqual(ptr['conversation_id'], 'ses_MixCase1')
		self.assertEqual(ptr['platform'], 'opencode')
		cached_hit = ActiveTurnPointer.resolve_turn_context(pay)
		self.assertIsNotNone(cached_hit)
		self.assertEqual(cached_hit['turn_key'], tk)
		fallback_hit = ActiveTurnPointer.resolve_turn_context(pay, settings_fn=lambda: {})
		self.assertIsNotNone(fallback_hit)
		self.assertEqual(fallback_hit['turn_key'], tk)
		self.assertIsNone(ActiveTurnPointer.resolve_turn_context({**pay, 'conversationId': 'ses_SubChild1', 'sessionId': 'ses_SubChild1'}))
	# @used-by :mod:`unittest`
	def test_02_gate_enforcement_policy_opencode_turn_binding_and_lite_lease(self):
		proj = (self.root / 'oc_pol').resolve()
		turns_dir = proj / '\ua616/data/turns'
		turns_dir.mkdir(parents=True)
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Pol01', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Pol01', 'user', 1, 100, 100, json.dumps({'text': 'Audit'})))
			conn.commit()
		finally:
			conn.close()
		tk = dfh_expected_turn_key(db.parent, 'ses_Pol01', 1, platform='opencode')
		(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': 'ses_Pol01', 'key': tk, 'native_backend': str(db.parent.resolve()), 'native_start_step': 1, 'native_turn_id': 'oc-ses_Pol01-1', 'platform': 'opencode', 'status': 'open'}), encoding='utf-8')
		pay = {'conversationId': 'ses_pol01', 'cwd': str(proj), 'dbPath': str(db), 'instance': 'A6.O', 'platform': 'opencode', 'sessionId': 'ses_pol01'}
		bound = GateEnforcementPolicy.resolve_pre_tool_turn_binding(pay)
		self.assertIsNotNone(bound)
		self.assertEqual(bound, (turns_dir, 'ses_Pol01', tk))
		LiteOverrideStore.enable(turns_dir, 'ses_Pol01', tk, consent={'authorized': True, 'source': 'user'}, reason='Verified explicit lite override for OpenCode policy test')
		lease_hit = GateEnforcementPolicy.resolve_pre_tool_lease(pay)
		self.assertIsNotNone(lease_hit)
		self.assertEqual(lease_hit[:3], (turns_dir, 'ses_Pol01', tk))
	# @used-by :mod:`unittest`
	def test_03_turn_telemetry_recorder_opencode_primary_and_child_attribution(self):
		proj = (self.root / 'oc_tel').resolve()
		turns_dir = proj / '\ua616/data/turns'
		turns_dir.mkdir(parents=True)
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_TelP1', proj.as_posix())
			self._put_session(conn, 'ses_TelC1', proj.as_posix(), parent_id='ses_TelP1')
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_TelP1', 'user', 1, 100, 100, json.dumps({'text': 'Edit code'})))
			conn.commit()
		finally:
			conn.close()
		tk = dfh_expected_turn_key(db.parent, 'ses_TelP1', 1, platform='opencode')
		(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': 'ses_TelP1', 'key': tk, 'native_backend': str(db.parent.resolve()), 'native_start_step': 1, 'native_turn_id': 'oc-ses_TelP1-1', 'platform': 'opencode', 'status': 'open'}), encoding='utf-8')
		src_py = proj / 'app.py'
		p_pay = {'conversationId': 'ses_TelP1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_TelP1'}
		TurnTelemetryRecorder.record_allowed_telemetry('write_file', {'Content': 'x = 1\n', 'Path': str(src_py)}, p_pay)
		c_pay = {'conversationId': 'ses_TelC1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_TelC1'}
		TurnTelemetryRecorder.record_allowed_telemetry('write_file', {'Content': 'y = 2\n', 'Path': str(proj / 'util.py')}, c_pay)
		TurnTelemetryRecorder.record_allowed_telemetry('write_file', {'Content': 'z = 3\n', 'Path': str(proj / 'extra.py')}, {'conversationId': 'ses_NoDbChild', 'cwd': str(proj), 'platform': 'opencode'})
		bp = turns_dir / f'{tk}-budget.json'
		self.assertTrue(bp.is_file())
		snap = json.loads(bp.read_text(encoding='utf-8'))
		self.assertEqual(snap['production_write_count'], 2)
		self.assertEqual(snap['tool_step_count'], 1)
	# @used-by :mod:`unittest`
	def test_04_issue_first_pre_tool_opencode_blocks_allows_and_inherits_parent(self):
		proj = (self.root / 'oc_if').resolve()
		self._init_github_repo(proj)
		turns_dir = proj / '\ua616/data/turns'
		ev_dir = proj / '\ua616/KB/Evidence/GitHub/dmitry-ai__demo-oc'
		turns_dir.mkdir(parents=True)
		ev_dir.mkdir(parents=True)
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_IfP1', proj.as_posix())
			self._put_session(conn, 'ses_IfC1', proj.as_posix(), parent_id='ses_IfP1')
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_IfP1', 'user', 1, 100, 100, json.dumps({'text': 'Implement feature'})))
			conn.commit()
		finally:
			conn.close()
		target = proj / 'src/mod.py'
		pay_p = {'conversationId': 'ses_IfP1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_IfP1'}
		err = IssueFirstPreToolEvaluator('write_file', {'Content': 'def f():\n\treturn 1\n', 'Path': str(target)}, pay_p).evaluate()
		self.assertIsNotNone(err)
		self.assertIn('ISSUE-FIRST', err)
		conn = sqlite3.connect(db)
		try:
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a1', 'ses_IfP1', 'assistant', 2, 110, 120, json.dumps({'finish': 'tool-calls'})))
			out_json = json.dumps({'action': 'create', 'html_url': 'https://github.com/dmitry-ai/demo-oc/issues/12', 'number': 12, 'ok': True, 'repo': 'dmitry-ai/demo-oc', 'state': 'open'})
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('a1', 'ses_IfP1', 0, 'tool', 'c1', 110, 120, json.dumps({'name': 'shell', 'state': {'input': {'command': 'python df_github_issue.py create --repo dmitry-ai/demo-oc'}, 'metadata': {'exit': 0}, 'output': out_json, 'status': 'completed'}, 'type': 'tool'})))
			conn.commit()
		finally:
			conn.close()
		self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Content': 'def f():\n\treturn 1\n', 'Path': str(target)}, pay_p).evaluate())
		(ev_dir / 'issue-12.json').write_text(json.dumps({'issue': {'body': 'Parent issue', 'number': 12, 'state': 'open'}, 'number': 12, 'repo': 'dmitry-ai/demo-oc', 'state': 'open'}), encoding='utf-8')
		tk = dfh_expected_turn_key(db.parent, 'ses_IfP1', 1, platform='opencode')
		(turns_dir / f'{tk}.json').write_text(json.dumps({'conversation_id': 'ses_IfP1', 'github_issues': {'https://github.com/dmitry-ai/demo-oc/issues/12': {'number': 12, 'repo': 'dmitry-ai/demo-oc', 'state': 'open'}}, 'key': tk, 'native_start_step': 1, 'platform': 'opencode', 'role': 'primary', 'status': 'open'}), encoding='utf-8')
		pay_c = {'conversationId': 'ses_IfC1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_IfC1'}
		self.assertIsNone(IssueFirstPreToolEvaluator('write_file', {'Content': 'def f():\n\treturn 1\n', 'Path': str(target)}, pay_c).evaluate())
	# @used-by :mod:`unittest`
	def test_05_tdd_enforcement_pre_tool_opencode_red_first_gate(self):
		proj = (self.root / 'oc_tdd').resolve()
		self._init_github_repo(proj)
		(proj / 'tests').mkdir()
		db = self.root / 'OpenCode-A6/data/opencode/opencode.db'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_Tdd1', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Tdd1', 'user', 1, 100, 100, json.dumps({'text': 'Fix bug'})))
			conn.commit()
		finally:
			conn.close()
		prod_py = proj / 'src/calc.py'
		test_py = proj / 'tests/test_calc.py'
		pay = {'conversationId': 'ses_Tdd1', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_Tdd1'}
		err = TddEnforcement().evaluate_pre_tool_use('write_file', {'Content': 'def add(a, b):\n\treturn a + b\n', 'Path': str(prod_py)}, pay)
		self.assertIsNotNone(err)
		self.assertIn('RED', err.upper())
		test_py.write_text('import unittest\nclass T(unittest.TestCase):\n\tdef test_add(self):\n\t\tself.assertEqual(2, 3)\n', encoding='utf-8')
		conn = sqlite3.connect(db)
		try:
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a1', 'ses_Tdd1', 'assistant', 2, 110, 115, json.dumps({'finish': 'tool-calls'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('a1', 'ses_Tdd1', 0, 'tool', 'tw1', 110, 115, json.dumps({'name': 'write', 'state': {'input': {'content': test_py.read_text(encoding='utf-8'), 'path': str(test_py)}, 'status': 'completed'}, 'type': 'tool'})))
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('a2', 'ses_Tdd1', 'assistant', 3, 116, 120, json.dumps({'finish': 'tool-calls'})))
			conn.execute('INSERT INTO session_part VALUES (?,?,?,?,?,?,?,?)', ('a2', 'ses_Tdd1', 0, 'tool', 'tr1', 116, 120, json.dumps({'name': 'shell', 'state': {'input': {'command': 'pytest -x tests/test_calc.py', 'workdir': str(proj)}, 'metadata': {'exit': 1}, 'output': 'FAILED tests/test_calc.py::T::test_add\n1 failed in 0.1s\n', 'status': 'completed'}, 'type': 'tool'})))
			conn.commit()
		finally:
			conn.close()
		self.assertIsNone(TddEnforcement().evaluate_pre_tool_use('write_file', {'Content': 'def add(a, b):\n\treturn a + b\n', 'Path': str(prod_py)}, pay))
	# @used-by :mod:`unittest`
	def test_06_hook_startup_budget_zero_violations_for_wave6b(self):
		repo = Path(__file__).resolve().parents[1]
		for rel in HookStartupBudgetSpecification.TARGET_RULES:
			p = repo / rel
			if p.is_file():
				self.assertEqual(HookStartupBudgetSpecification.evaluate_source(rel, p.read_text(encoding='utf-8')), [], rel)
	# @used-by :mod:`unittest`
	def test_07_r2_custom_db_worktree_cycle_handoff_o1_and_readonly_fastpath(self):
		from Df.Harness.lib import hook_opencode_ops, hook_opencode_pretool_ops
		proj = (self.root / 'oc_r2').resolve()
		self._init_github_repo(proj)
		turns_dir, wt_dir = (proj / '\ua616/data/turns', proj / '\ua616/data/worktrees/wt1')
		turns_dir.mkdir(parents=True)
		wt_dir.mkdir(parents=True)
		db = self.root / 'custom-store/custom.sqlite'
		conn = self._init_db(db)
		try:
			self._put_session(conn, 'ses_CycA', proj.as_posix(), parent_id='ses_CycB')
			self._put_session(conn, 'ses_CycB', proj.as_posix(), parent_id='ses_CycA')
			self._put_session(conn, 'ses_Wt01', proj.as_posix())
			conn.execute('INSERT INTO session_message VALUES (?,?,?,?,?,?,?)', ('u1', 'ses_Wt01', 'user', 1, 1000, 1000, json.dumps({'text': 'Work on #42'})))
			conn.commit()
		finally:
			conn.close()
		self.assertIsNone(hook_opencode_pretool_ops.dfh_oc_root_parent_cid({'conversationId': 'ses_CycA', 'dbPath': str(db), 'platform': 'opencode'}, 'ses_CycA'))
		evs, reqs, _ = hook_opencode_pretool_ops.dfh_oc_extract_issue_first_events({'conversationId': 'ses_Wt01', 'cwd': str(wt_dir), 'dbPath': str(db), 'platform': 'opencode'}, cwd=wt_dir)
		self.assertEqual(evs, [])
		self.assertTrue(any(('#42' in str(rq.get('text') or '') for rq in reqs)), reqs)
		tk_h = dfh_expected_turn_key(db.parent, 'ses_Wt01', 1, platform='opencode')
		(turns_dir / f'{tk_h}.json').write_text(json.dumps({'conversation_id': 'ses_Wt01', 'handed_off_to': {'project_root': str(self.root / 'missing_target')}, 'key': tk_h, 'native_start_step': 1, 'platform': 'opencode', 'status': 'handed_off'}), encoding='utf-8')
		pay_wt = {'conversationId': 'ses_Wt01', 'cwd': str(proj), 'dbPath': str(db), 'platform': 'opencode', 'sessionId': 'ses_Wt01'}
		with mock.patch.object(hook_opencode_ops, 'dfh_oc_load_stop_segment', side_effect=AssertionError('N+1 stop scan forbidden')):
			self.assertIsNone(ActiveTurnPointer.resolve_turn_context(pay_wt, settings_fn=lambda: {}))
			self.assertIsNone(GateEnforcementPolicy.resolve_pre_tool_turn_binding(pay_wt))
		self.assertIsNone(ActiveTurnPointer.read(turns_dir, 'ses_Wt01'))
		with mock.patch.object(hook_opencode_pretool_ops, 'dfh_oc_extract_issue_first_events', side_effect=AssertionError('must skip readonly cmd')):
			self.assertIsNone(IssueFirstPreToolEvaluator('run_command', {'CommandLine': 'git --no-optional-locks status'}, pay_wt).evaluate())
if '__main__' == __name__:
	unittest.main()
