# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.FreestyleReadOnlyGuard import FreestyleReadOnlyGuard
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.lib.hook_budget_ops import dfh_evaluate_hot_hook_transitive_budgets
import atexit
import json
import shutil
import tempfile
import unittest
# 2026-12-31
# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
# https://github.com/dmitry-ai/harness/issues/1566
class T231(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t231_')).resolve()
	_WT = Path(__file__).resolve().parents[2]
	_WARM = (AspectCatalog.build_registry(), StageAdapter.resolve_policy(turns_dir=_TMP))
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		from Df.Harness.Gate.AsyncPollingPreToolGate import AsyncPollingPreToolGate
		tdir, log_f, pay = self._seed_env('t1', 'tk1')
		self._append_rows(log_f, [{'content': 'Go', 'step_index': 0, 'type': 'USER_INPUT'}, {'tool_calls': [{'args': {'CommandLine': 'python x.py'}, 'name': 'run_command'}], 'step_index': 1, 'type': 'PLANNER_RESPONSE'}, {'content': 'Tool is running as a background task with task id: c/task-1', 'step_index': 2, 'type': 'GENERIC'}])
		gate = AsyncPollingPreToolGate()
		with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value={'session_id': 'c1', 't_path': str(log_f), 'turn_key': 'tk1', 'turns_dir': str(tdir)}):
			for idx, (tname, act) in enumerate((('manage_task', 'list'), ('manage_task', 'status'), ('manage_subagents', 'list')), start=1):
				self.assertIsNone(gate.check(tname, {'Action': act}, pay), msg=f'poll {idx}')
				self._append_rows(log_f, [{'tool_calls': [{'args': {'Action': act}, 'name': tname}], 'step_index': 2 + idx * 2, 'type': 'PLANNER_RESPONSE'}, {'content': 'running', 'step_index': 3 + idx * 2, 'type': 'GENERIC'}])
			denied = gate.check('manage_task', {'Action': 'status', 'TaskId': 'c/task-1'}, pay)
		self.assertIsNotNone(denied)
		self.assertIn('EXEC-4-POLLING-GATE', str(denied))
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		from Df.Harness.Gate.AsyncPollingPreToolGate import AsyncPollingPreToolGate
		tdir, log_f, pay = self._seed_env('t2', 'tk2')
		self._append_rows(log_f, [{'content': 'Go', 'step_index': 0, 'type': 'USER_INPUT'}])
		gate = AsyncPollingPreToolGate()
		with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value={'session_id': 'c2', 't_path': str(log_f), 'turn_key': 'tk2', 'turns_dir': str(tdir)}):
			for _ in range(3):
				self.assertIsNone(gate.check('manage_task', {'Action': 'list'}, pay))
			self._append_rows(log_f, [{'content': 'Stop Gate: wait', 'step_index': 4, 'type': 'SYSTEM_MESSAGE'}, {'content': 'Context Meter: steps=5', 'step_index': 5, 'type': 'SYSTEM_MESSAGE'}])
			self.assertIsNotNone(gate.check('manage_task', {'Action': 'status'}, pay))
			self._append_rows(log_f, [{'content': '[Message] timestamp=2026-12-31T00:00:00Z sender=c2/task-1 content=finished', 'step_index': 6, 'type': 'SYSTEM_MESSAGE'}])
			self.assertIsNone(gate.check('manage_task', {'Action': 'list'}, pay))
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		from Df.Harness.Gate.AsyncPollingPreToolGate import AsyncPollingPreToolGate
		tdir, log_f, pay = self._seed_env('t3', 'tk3')
		self._append_rows(log_f, [{'content': 'Go', 'step_index': 0, 'type': 'USER_INPUT'}])
		gate = AsyncPollingPreToolGate()
		with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value={'session_id': 'c3', 't_path': str(log_f), 'turn_key': 'tk3', 'turns_dir': str(tdir)}):
			for _ in range(3):
				self.assertIsNone(gate.check('manage_task', {'Action': 'list'}, pay))
			self._append_rows(log_f, [{'tool_calls': [{'args': {'focus': 'Working'}, 'name': 'update_focus'}], 'step_index': 4, 'type': 'PLANNER_RESPONSE'}, {'content': 'OK', 'step_index': 5, 'type': 'GENERIC'}, {'tool_calls': [{'args': {'Action': 'list'}, 'name': 'manage_task'}, {'args': {'CommandLine': 'git push -f'}, 'name': 'run_command'}], 'step_index': 6, 'type': 'PLANNER_RESPONSE'}, {'content': 'running', 'step_index': 7, 'type': 'GENERIC'}, {'content': 'Tool call denied by pre-tool hook: REJECTED', 'step_index': 8, 'type': 'GENERIC'}])
			self.assertIsNone(gate.check('manage_task', {'Action': 'kill', 'TaskId': 'c3/task-1'}, pay))
			self.assertIsNone(gate.check('manage_task', {'Action': 'send_input', 'Input': 'y', 'TaskId': 'c3/task-1'}, pay))
			self.assertIsNone(gate.check('manage_subagents', {'Action': 'kill_all'}, pay))
			self.assertIsNone(gate.check('update_focus', {'focus': 'Working'}, pay))
			self.assertIsNotNone(gate.check('manage_subagents', {'Action': 'list'}, pay))
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		tdir, log_f, pay = self._seed_env('t4', 'tk4')
		self._append_rows(log_f, [{'content': 'Go', 'step_index': 0, 'type': 'USER_INPUT'}])
		self.assertEqual(frozenset({'manage_subagents', 'manage_task'}), PreToolRegistry.BUILTIN_TOOLS_MANIFEST.get('async_polling'))
		self.assertFalse(any(('update_focus' in tools for tools in PreToolRegistry.BUILTIN_TOOLS_MANIFEST.values())))
		self.assertIn('async_polling', GateEnforcementPolicy.NON_WAIVABLE_PRE_TOOL_MODULES)
		self.assertEqual(('gate.async_polling',), HarnessGateSpecs.aspect_ids_for_pre_tool('async_polling'))
		subset = [g for g in PreToolRegistry.discover(tool_name='manage_task') if 'agent_tools.gates.async_polling' == g['module']]
		self.assertEqual(1, len(subset))
		pol_em = TurnAspectPolicy.empty().with_emergency(True)
		pol_fs = TurnAspectPolicy.empty().with_freestyle(True)
		with patch.object(PreToolRegistry, 'discover', return_value=subset), patch.object(FreestyleReadOnlyGuard, 'fast_path_decision', return_value=None), patch.object(GateEnforcementPolicy, 'resolve_pre_tool_lease', return_value=None), patch.object(StageAdapter, 'refresh_on_pre_tool_denial', return_value=None), patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value={'session_id': 'c4', 't_path': str(log_f), 'turn_key': 'tk4', 'turns_dir': str(tdir)}):
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
				for _ in range(3):
					self.assertEqual('allow', PreToolRegistry().run('manage_task', {'Action': 'list'}, pay, record_stall=False)['decision'])
				self.assertEqual('deny', PreToolRegistry().run('manage_task', {'Action': 'status'}, pay, record_stall=False)['decision'])
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_em):
				self.assertEqual('allow', PreToolRegistry().run('manage_task', {'Action': 'status'}, pay, record_stall=False)['decision'])
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_fs):
				self.assertEqual('allow', PreToolRegistry().run('manage_task', {'Action': 'status'}, pay, record_stall=False)['decision'])
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		from Df.Harness.Gate.AsyncPollingPreToolGate import AsyncPollingPreToolGate
		from Df.Harness.lib.hook_runtime_ops import dfh_iter_turn_state_files
		tdir, log_f, pay = self._seed_env('t5', 'tk5')
		self._append_rows(log_f, [{'content': 'Go with initial payload', 'step_index': 0, 'type': 'USER_INPUT'}, {'content': 'Extra row before truncation', 'step_index': 1, 'type': 'PLANNER_RESPONSE'}])
		gate = AsyncPollingPreToolGate()
		with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value={'session_id': 'c5', 't_path': str(log_f), 'turn_key': 'tk5', 'turns_dir': str(tdir)}):
			self.assertIsNone(gate.check('manage_task', {'Action': 'list'}, pay))
			cur_p = AsyncPollingPreToolGate.cursor_file_path(tdir, 'tk5')
			self.assertTrue(cur_p.is_file())
			self.assertTrue(cur_p.with_suffix('.lock').is_file() and [] == dfh_iter_turn_state_files(tdir))
			c1 = json.loads(cur_p.read_text(encoding='utf-8'))
			self.assertEqual((1, log_f.stat().st_size), (c1['polls'], c1['offset']))
			self.assertNotIn('anchor_offset', c1)
			log_f.write_bytes((json.dumps({'content': 'New', 'step_index': 0, 'type': 'USER_INPUT'}) + '\n').encode('utf-8'))
			self.assertIsNone(gate.check('manage_task', {'Action': 'list'}, pay))
			c2 = json.loads(cur_p.read_text(encoding='utf-8'))
			self.assertEqual(1, c2['polls'])
		self.assertEqual([], dfh_evaluate_hot_hook_transitive_budgets(self._WT, ('scripts/check_rules_and_server_gate.py',)))
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`T231.t1()`
	# @used-by :meth:`T231.t2()`
	# @used-by :meth:`T231.t3()`
	# @used-by :meth:`T231.t4()`
	# @used-by :meth:`T231.t5()`
	@staticmethod
	def _append_rows(log_f: Path, rows: list[dict]) -> None:
		with log_f.open('ab') as fh:
			for row in rows:
				fh.write((json.dumps(row, ensure_ascii=False) + '\n').encode('utf-8'))
	# 2026-12-31
	# "Add AsyncPollingPreToolGate with 3-read diagnostic window":
	# https://github.com/dmitry-ai/harness/issues/1566
	# @used-by :meth:`T231.t1()`
	# @used-by :meth:`T231.t2()`
	# @used-by :meth:`T231.t3()`
	# @used-by :meth:`T231.t4()`
	# @used-by :meth:`T231.t5()`
	@classmethod
	def _seed_env(cls, name: str, tk: str) -> tuple[Path, Path, dict]:
		root = cls._TMP / name
		tdir = root / 'ꘖ/data/turns'
		tdir.mkdir(parents=True, exist_ok=True)
		log_f = root / 'transcript_full.jsonl'
		log_f.write_bytes(b'')
		return (tdir, log_f, {'conversationId': tk, 'cwd': str(root), 'transcriptPath': str(log_f)})
if '__main__' == __name__:
	unittest.main()