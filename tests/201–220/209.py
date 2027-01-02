# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.PreToolDecisionComposer import PreToolDecisionComposer
from Df.Harness.Gate.PreToolPostAllowRecorder import PreToolPostAllowRecorder
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
from Df.Harness.Hook.RulesServerGate import RulesServerGate
import atexit
import shutil
import tempfile
import unittest
# 2026-12-31
# "Normalize cross-platform shell PreToolUse composition pipeline":
# https://github.com/dmitry-ai/harness/issues/1491
class T209(unittest.TestCase):
	_TMP = Path(tempfile.mkdtemp(prefix='df_t209_')).resolve()
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(frozenset({'bash', 'exec', 'exec_command', 'run_command', 'shell'}), ShellCallNormalizer.SHELL_TOOLS)
		for tool in ('bash', 'exec', 'exec_command', 'run_command', 'shell'):
			self.assertTrue(ShellCallNormalizer.is_shell_tool(tool))
		self.assertFalse(ShellCallNormalizer.is_shell_tool('write_file'))
		orig = {'cmd': 'echo hi'}
		norm = ShellCallNormalizer.normalize_args('exec', orig)
		self.assertEqual('echo hi', norm['CommandLine'])
		self.assertNotIn('CommandLine', orig)
		self.assertEqual('cmd', ShellCallNormalizer.primary_cmd_key(orig))
		self.assertEqual('command', ShellCallNormalizer.primary_cmd_key({'command': 'ls'}))
		self.assertEqual('CommandLine', ShellCallNormalizer.primary_cmd_key({'CommandLine': 'ls'}))
		self.assertEqual('run_command', ShellCallNormalizer.canonical_tool_name('exec'))
		self.assertEqual('run_command', ShellCallNormalizer.canonical_tool_name('bash'))
		self.assertEqual('write_file', ShellCallNormalizer.canonical_tool_name('write_file'))
		self.assertFalse(hasattr(ShellCallNormalizer, 'scoped_parse_cache'))
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		base = {'decision': 'allow'}
		d1 = PreToolDecisionComposer.merge_allow(base, {'decision': 'allow', 'overwrite': {'CommandLine': 'echo fixed'}, 'reason': 'HINT-1', 'additionalContext': 'must_strip'}, cmd_key='command')
		self.assertEqual({'decision': 'allow', 'overwrite': {'command': 'echo fixed'}, 'reason': 'HINT-1'}, d1)
		self.assertNotIn('additionalContext', d1)
		d2 = PreToolDecisionComposer.merge_allow(d1, {'decision': 'allow', 'overwrite': {'WaitMsBeforeAsync': 10000}, 'reason': 'HINT-2'}, cmd_key='command')
		self.assertEqual({'command': 'echo fixed', 'WaitMsBeforeAsync': 10000}, d2['overwrite'])
		self.assertEqual('HINT-1; HINT-2', d2['reason'])
		eff = PreToolDecisionComposer.effective_args({'command': 'echo old'}, d2)
		self.assertEqual('echo fixed', eff['command'])
		self.assertEqual('echo fixed', eff['CommandLine'])
		dec, gname, greason = PreToolDecisionComposer.apply_gate_result(d2, 'blocked', 'TEST-GATE', cmd_key='command')
		self.assertEqual(('deny', 'TEST-GATE', 'blocked'), (dec['decision'], gname, greason))
		self.assertTrue(PreToolDecisionComposer.is_deny_result({'decision': 'deny', 'reason': 'x'}))
		self.assertFalse(PreToolDecisionComposer.is_deny_result({'decision': 'allow', 'reason': 'ok'}))
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		seen: list[tuple[str, str]] = []
		# @used-by :meth:`T209.t3()`
		def _g1(n, a, _p):
			seen.append((n, str(a.get('CommandLine') or '')))
			return {'decision': 'allow', 'overwrite': {'CommandLine': 'git --no-optional-locks status'}, 'reason': 'REWRITTEN'}
		# @used-by :meth:`T209.t3()`
		def _g2(n, a, _p):
			seen.append((n, str(a.get('CommandLine') or '')))
			return {'decision': 'allow', 'overwrite': {'WaitMsBeforeAsync': 9000}, 'reason': 'WAITED'}
		gates = [{'check': _g1, 'module': 'x.g1', 'name': 'G1', 'priority': 10, 'tools': frozenset({'run_command'})}, {'check': _g2, 'module': 'x.g2', 'name': 'G2', 'priority': 20, 'tools': frozenset({'run_command'})}]
		with patch.object(PreToolRegistry, 'discover', return_value=gates):
			res = PreToolRegistry(pkg_name='custom.gates').run('exec', {'cmd': 'git status'}, {}, record_stall=False)
		self.assertEqual([('run_command', 'git status'), ('run_command', 'git --no-optional-locks status')], seen)
		self.assertEqual({'decision': 'allow', 'overwrite': {'WaitMsBeforeAsync': 9000, 'cmd': 'git --no-optional-locks status'}, 'reason': 'REWRITTEN; WAITED'}, res)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		found = {g['name'] for g in PreToolRegistry.discover(tool_name='exec')}
		self.assertIn('EXEC-1-LEGACY-POWERSHELL-GATE', found)
		self.assertIn('EXEC-5-MAIN-CHECKOUT-GIT-GATE', found)
		pay = {'cwd': str(self._TMP), 'toolCall': {'args': {'command': 'pytest -q tests/1.py'}, 'name': 'bash'}}
		prev = {'decision': 'allow', 'overwrite': {'command': 'pytest tests/1.py'}, 'reason': 'PAVED'}
		seen_ff: list[str] = []
		# @used-by :meth:`T209.t4()`
		def _ff(_n, a, cwd=None):
			seen_ff.append(str(a.get('CommandLine') or ''))
			return (None, {'CommandLine': 'pytest -x tests/1.py', 'WaitMsBeforeAsync': 10000})
		with patch('agent_tools.gates.run_pre_tool_gates', return_value=prev), patch('agent_tools.failfast_gate.evaluate_pre_tool_use_test_failfast', side_effect=_ff), patch('Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.allows_hook_gate', return_value=False), patch('Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_telemetry') as m_tel, patch('Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.record_allowed_call') as m_if:
			res = RulesServerGate(pay).run()
		self.assertEqual(['pytest tests/1.py'], seen_ff)
		self.assertEqual('pytest -x tests/1.py', res['overwrite']['command'])
		self.assertEqual(10000, res['overwrite']['WaitMsBeforeAsync'])
		self.assertIn('PAVED', res['reason'])
		self.assertTrue(m_tel.called and m_if.called)
		self.assertEqual('pytest -x tests/1.py', m_tel.call_args[0][1]['CommandLine'])
		self.assertEqual('run_command', m_if.call_args[0][0])
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		self.assertTrue(ShellCallNormalizer.SHELL_TOOLS <= TurnTelemetryRecorder.STEP_TOOLS)
		self.assertTrue(ShellCallNormalizer.SHELL_TOOLS <= TurnTelemetryRecorder.WRITE_TOOLS)
		tdir = self._TMP / 't5_turns'
		tdir.mkdir(exist_ok=True)
		binding = {'canon_root': self._TMP, 'log_file': None, 'rows': [], 'session_id': 'cid', 'turn_id': 'ag-cid-1', 'turn_key': 'tk5', 'turns_dir': tdir}
		with patch('Df.Harness.Gate.HookWorkspaceLocator.HookWorkspaceLocator.resolve_payload_workspace', return_value=('cid', self._TMP, None, None)), patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=binding) as m_ctx, patch('Df.Harness.Gate.TurnBudgetCounter.TurnBudgetCounter.record_write_telemetry') as m_rec:
			TurnTelemetryRecorder.record_allowed_write_telemetry('exec', {'cmd': 'echo x > foo.py'}, {'cwd': str(self._TMP)})
			step_out = TurnTelemetryRecorder.record_allowed_step_telemetry('exec', {'cmd': 'python harness.py answer-prepare .'}, {'cwd': str(self._TMP)})
		self.assertEqual(1, m_ctx.call_count)
		self.assertTrue(m_rec.called)
		self.assertTrue(str(m_rec.call_args[0][0]).endswith('foo.py'))
		self.assertIsNone(step_out)
		self.assertIn('exec', PreToolPostAllowRecorder.SHELL_TOOLS)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		rec = PreToolPostAllowRecorder('agent_tools.gates')
		tdir = self._TMP / 't6_turns'
		tdir.mkdir(exist_ok=True)
		pay = {'conversationId': '11111111-1111-1111-1111-111111111111', 'cwd': str(self._TMP)}
		bind = {'canon_root': self._TMP, 'log_file': None, 'session_id': '11111111-1111-1111-1111-111111111111', 'turn_id': 'ag-1-1', 'turn_key': 'tk6', 'turns_dir': tdir}
		with patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=bind), patch('Df.Harness.Receipt.ExecutionReceiptRepository.ExecutionReceiptRepository.is_suppressed', return_value=False):
			rec.record_post_allow(('exec', {'cmd': 'echo ok > out.py'}), pay, {'decision': 'allow'}, defer_shell=False)
			rec.record_unresolved_action('exec', {'cmd': 'echo ok > out.py'}, pay, {'decision': 'deny', 'reason': 'REJECTED (TEST-GATE): blocked'})
			rec.record_stall_outcome(('bash', {'command': 'echo fail'}), pay, {'decision': 'deny', 'reason': 'REJECTED (TEST-GATE): blocked'}, ('TEST-GATE', 'blocked'))
		self.assertEqual(1, len(list(tdir.glob('*unresolved-actions.json'))))
		self.assertTrue((tdir / 'tk6-stall.json').is_file())
		self.assertEqual(1, len(list(tdir.glob('*receipts*.jsonl'))))
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		calls = {'n': 0}
		# @used-by :meth:`T209.t7()`
		def _gate(_n, _a, _p):
			calls['n'] += 1
			return {'decision': 'deny', 'reason': 'first deny'} if 1 == calls['n'] else {'decision': 'allow', 'overwrite': {'CommandLine': 'echo refreshed'}, 'reason': 'REFRESHED'}
		pol1 = SimpleNamespace(is_emergency=lambda: False, is_unrestricted=lambda: False, policy_sha256='sha1')
		pol2 = SimpleNamespace(is_emergency=lambda: False, is_unrestricted=lambda: False, policy_sha256='sha2')
		gate = {'check': _gate, 'module': 'agent_tools.gates.legacy_powershell', 'name': 'G-REF', 'priority': 10, 'tools': frozenset({'run_command'})}
		with patch.object(PreToolRegistry, 'discover', return_value=[gate]), patch('Df.Harness.Aspect.StageAdapter.StageAdapter.resolve_policy_for_pre_tool', return_value=pol1), patch('Df.Harness.Aspect.StageAdapter.StageAdapter.refresh_on_pre_tool_denial', return_value=pol2), patch('Df.Harness.Gate.GateEnforcementPolicy.GateEnforcementPolicy.allows_pre_tool_module', return_value=False):
			res = PreToolRegistry(pkg_name='agent_tools.gates').run('exec', {'cmd': 'echo raw'}, {}, record_stall=False)
		self.assertEqual(2, calls['n'])
		self.assertEqual({'decision': 'allow', 'overwrite': {'cmd': 'echo refreshed'}, 'reason': 'REFRESHED'}, res)
	# 2026-12-31
	# "Normalize cross-platform shell PreToolUse composition pipeline":
	# https://github.com/dmitry-ai/harness/issues/1491
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		tdir = self._TMP / 't8_turns'
		tdir.mkdir(exist_ok=True)
		pay = {'conversationId': '22222222-2222-2222-2222-222222222222', 'cwd': str(self._TMP), 'toolCall': {'args': {'command': 'echo fail'}, 'name': 'bash'}}
		bind = {'canon_root': self._TMP, 'log_file': None, 'session_id': '22222222-2222-2222-2222-222222222222', 'turn_id': 'ag-2-1', 'turn_key': 'tk8', 'turns_dir': tdir}
		deny = {'decision': 'deny', 'reason': 'REJECTED (TEST-GATE): fail'}
		with patch('Df.Harness.Gate.FreestyleReadOnlyGuard.FreestyleReadOnlyGuard.is_fast_path_payload', return_value=False), patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=bind), patch('agent_tools.gates.run_pre_tool_gates', side_effect=[deny, {'decision': 'allow'}]), patch('Df.Harness.Gate.TurnTelemetryRecorder.TurnTelemetryRecorder.record_allowed_telemetry'), patch('Df.Harness.Issue.IssueFirstPreToolReceipt.IssueFirstPreToolReceipt.record_allowed_call'):
			res = RulesServerGate(pay).run()
			self.assertEqual('deny', res['decision'])
			self.assertTrue((tdir / 'tk8-stall.json').is_file())
			ok = RulesServerGate(pay).run()
			self.assertEqual('allow', ok['decision'])
			self.assertIsNone(StallCircuitGate().check('run_command', {'CommandLine': 'echo ok'}, pay))
	# 2027-01-02
	# "Recognize V3 recyclable worktrees in TurnTelemetryRecorder.__is_meta_write_path":
	# https://github.com/dmitry-ai/harness/issues/1695
	# @used-by :mod:`unittest`
	# @used-by pytest
	def t9(self) -> None:
		tdir = self._TMP / 't9_turns'
		tdir.mkdir(exist_ok=True)
		wt_file = self._TMP / 'ꘖ/♺/worktrees/demo/scripts/a.py'
		meta_file = self._TMP / 'ꘖ/♺/scratch/x.py'
		bind = {'canon_root': self._TMP, 'log_file': None, 'rows': [], 'session_id': 'cid', 'turn_id': 'ag-cid-9', 'turn_key': 'tk9', 'turns_dir': tdir}
		with patch('Df.Harness.Gate.HookWorkspaceLocator.HookWorkspaceLocator.resolve_payload_workspace', return_value=('cid', self._TMP, None, None)), patch('Df.Harness.Gate.ActiveTurnPointer.ActiveTurnPointer.resolve_turn_context', return_value=bind) as m_ctx, patch('Df.Harness.Gate.TurnBudgetCounter.TurnBudgetCounter.record_write_telemetry') as m_rec:
			TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Path': str(meta_file)}, {'cwd': str(self._TMP)})
			TurnTelemetryRecorder.record_allowed_write_telemetry('write_file', {'Path': str(wt_file)}, {'cwd': str(self._TMP)})
		self.assertEqual(1, m_ctx.call_count)
		self.assertTrue(m_rec.called and str(m_rec.call_args[0][0]).endswith('a.py'))
