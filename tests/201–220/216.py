# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
# 2026-12-31
# "Defer PreToolUse advisory flush across RulesServerGate fail-fast":
# https://github.com/dmitry-ai/harness/issues/1519
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
# https://github.com/dmitry-ai/harness/issues/1565
from Df.Harness.Gate.CodeSizeChecker import CodeSizeChecker
from Df.Harness.Gate.CodeSizePreToolGate import CodeSizePreToolGate
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.LegacyPowerShellGate import LegacyPowerShellGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
from Df.Harness.Hook.RulesServerGate import RulesServerGate
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
# https://github.com/dmitry-ai/harness/issues/1565
from Df.Harness.Tdd.Enforcement import Enforcement
from agent_tools import failfast_gate
from agent_tools.gates import legacy_powershell
import atexit
import shutil
import tempfile
import unittest
# 2026-12-31
# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
# https://github.com/dmitry-ai/harness/issues/1513
class T216(unittest.TestCase):
	_ONLY_GATE = [g for g in PreToolRegistry.discover(tool_name='run_command') if 'agent_tools.gates.legacy_powershell' == g['module']]
	_TMP = Path(tempfile.mkdtemp(prefix='df_t216_')).resolve()
	_WARM = (GateEnforcementPolicy, IssueFirstPreToolReceipt, StageAdapter, StallCircuitGate, TurnTelemetryRecorder)
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertEqual(ShellCallNormalizer.SHELL_TOOLS, LegacyPowerShellGate.TOOLS)
		self.assertEqual(ShellCallNormalizer.SHELL_TOOLS, legacy_powershell.TOOLS)
		self.assertEqual(ShellCallNormalizer.SHELL_TOOLS, PreToolRegistry.BUILTIN_TOOLS_MANIFEST['legacy_powershell'])
		gate = LegacyPowerShellGate()
		self.assertIsInstance(LegacyPowerShellGate.check_command(self._join('powershell', '-File', 'a.ps1')), str)
		for tool, key in (('run_command', 'CommandLine'), ('bash', 'command'), ('exec', 'cmd'), ('exec_command', 'cmd'), ('shell', 'command')):
			res = gate.check(tool, {key: self._join('powershell.exe', '-File', 'a.ps1')}, {})
			self.assertIsInstance(res, dict, tool)
			self.assertEqual('allow', res['decision'])
			self.assertEqual('pwsh.exe -NoProfile -File a.ps1', res['overwrite']['CommandLine'])
			self.assertIn('[HARNESS HINT]', res['reason'])
		self.assertIsNone(gate.check('run_command', {'CommandLine': 'pwsh.exe -NoProfile -File a.ps1'}, {}))
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		gate = LegacyPowerShellGate()
		cases = (
			('powershell.exe -NoProfile -File run.ps1', 'pwsh.exe -NoProfile -File run.ps1'),
			('powershell.exe -ex Bypass -noprofi -co 1', 'pwsh.exe -ex Bypass -noprofi -co 1'),
			('powershell.exe -NoProfile "Write-Output 1"', self._join('pwsh.exe', '-NoProfile', '-Command', '"Write-Output 1"')),
			('powershell.exe "Write-Output 1"', self._join('pwsh.exe', '-NoProfile', '-Command', '"Write-Output 1"')),
			('"C:\\Windows\\System32\\WindowsPowerShell\\v1.0\\powershell.exe" -File run.ps1', 'pwsh.exe -NoProfile -File run.ps1'),
			('powershell.exe -File a.ps1 && powershell -NoP -File b.ps1', 'pwsh.exe -NoProfile -File a.ps1 && pwsh.exe -NoP -File b.ps1'),
		)
		for raw, expected in cases:
			res = gate.check('run_command', {'CommandLine': raw}, {})
			self.assertIsInstance(res, dict, raw)
			self.assertEqual(expected, res['overwrite']['CommandLine'], raw)
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		gate = LegacyPowerShellGate()
		denied = (
			'powershell_ise.exe',
			'powershell.exe -Version 5.1 -File a.ps1',
			'powershell.exe -ve 5.1 -NoProfile -File a.ps1',
			'powershell.exe -PSConsoleFile a.psc1 -File a.ps1',
			'powershell.exe -ps a.psc1 -File a.ps1',
			'powershell.exe -ImportSystemModules -File a.ps1',
			'powershell.exe -NoProfile -',
			'cmd /c "powershell.exe -File a.ps1"',
			self._join('pwsh', '-NoProfile', '-c', '"powershell.exe -File a.ps1"'),
			'powershell.exe -File a.ps1 && powershell_ise.exe',
		)
		for cmd in denied:
			res = gate.check('run_command', {'CommandLine': cmd}, {})
			self.assertIsInstance(res, str, cmd)
			self.assertIn('EXEC-1', res, cmd)
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		tdir = self._TMP / 't4_turns'
		tdir.mkdir(exist_ok=True)
		pay = {'conversationId': '11111111-1111-4111-8111-111111111111', 'cwd': str(self._TMP)}
		bind = {'canon_root': self._TMP, 'log_file': None, 'rows': [], 'session_id': pay['conversationId'], 'turn_id': 'ag-1', 'turn_key': 'tk216', 'turns_dir': tdir}
		with patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			r1 = PreToolRegistry().run('exec', {'cmd': 'powershell.exe -File a.ps1'}, pay, record_stall=False)
			r2 = PreToolRegistry().run('bash', {'command': 'powershell.exe -File b.ps1'}, pay, record_stall=False)
		self.assertEqual('allow', r1['decision'])
		self.assertEqual({'cmd': 'pwsh.exe -NoProfile -File a.ps1'}, r1['overwrite'])
		self.assertIn('[HARNESS HINT]', r1['reason'])
		self.assertEqual('allow', r2['decision'])
		self.assertEqual({'command': 'pwsh.exe -NoProfile -File b.ps1'}, r2['overwrite'])
		self.assertNotIn('reason', r2)
		self.assertEqual(1, len(AdvisoryBus.advisories_path(tdir, 'tk216').read_text(encoding='utf-8').splitlines()))
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		tdir = self._TMP / 't5_turns'
		tdir.mkdir(exist_ok=True)
		pay = {'conversationId': '22222222-1111-4111-8111-111111111111', 'cwd': str(self._TMP)}
		bind = {'canon_root': self._TMP, 'log_file': None, 'rows': [], 'session_id': pay['conversationId'], 'turn_id': 'ag-2', 'turn_key': 'tk216_atomic', 'turns_dir': tdir}
		deny_gate = {'check': lambda _n, _a, _p: 'downstream blocked', 'module': 'x.down', 'name': 'DOWN-GATE', 'priority': 125, 'tools': frozenset({'run_command'})}
		with patch.object(PreToolRegistry, 'discover', return_value=[*self._ONLY_GATE, deny_gate]), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			denied = PreToolRegistry().run('exec', {'cmd': 'powershell.exe -File a.ps1 >nul'}, pay, record_stall=False)
		self.assertEqual('deny', denied['decision'])
		self.assertFalse(AdvisoryBus.advisories_path(tdir, 'tk216_atomic').exists())
		with patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			ok = PreToolRegistry().run('exec', {'cmd': 'powershell.exe -File a.ps1'}, pay, record_stall=False)
		self.assertEqual('allow', ok['decision'])
		self.assertIn('[HARNESS HINT]', ok['reason'])
		self.assertNotIn('advisory', ok)
		self.assertEqual(1, len(AdvisoryBus.advisories_path(tdir, 'tk216_atomic').read_text(encoding='utf-8').splitlines()))
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		gate = LegacyPowerShellGate()
		unsafe = (
			'x=$(powershell.exe -File a.ps1)',
			'a=1; x=$(powershell.exe -File a.ps1)',
			'for i in 1 2 3; do powershell.exe -File a.ps1; done',
			'foreach ($x in @("a","b")) { powershell.exe "Write-Output $x" }',
			'foreach ($exe in @("powershell.exe", "python.exe")) { & $exe a.ps1 }',
			'$p = "powershell.exe"; & $p -File a.ps1',
		)
		for cmd in unsafe:
			res = gate.check('run_command', {'CommandLine': cmd}, {})
			self.assertIsInstance(res, str, cmd)
			self.assertIn('EXEC-1', res, cmd)
	# 2026-12-31
	# "Defer PreToolUse advisory flush across RulesServerGate fail-fast":
	# https://github.com/dmitry-ai/harness/issues/1519
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		tdir = self._TMP / 't7_turns'
		tdir.mkdir(exist_ok=True)
		called: list[int] = []
		adv_gate = {'check': lambda _n, _a, _p: {'advisory': {'hint': 'read rule', 'on_allow': lambda: called.append(1), 'override_reason': 'k7', 'rule_id': 'W3A1-TEST'}, 'decision': 'allow', 'reason': '[HARNESS HINT] read rule'}, 'module': 'x.adv', 'name': 'ADV-GATE', 'priority': 12, 'tools': frozenset({'run_command'})}
		pay = {'conversationId': '33333333-1111-4111-8111-111111111111', 'cwd': str(self._TMP), 'toolCall': {'args': {'CommandLine': 'pytest tests/1.py'}, 'name': 'run_command'}}
		bind = {'canon_root': self._TMP, 'log_file': None, 'rows': [], 'session_id': pay['conversationId'], 'turn_id': 'ag-7', 'turn_key': 'tk216_ff', 'turns_dir': tdir}
		with patch.object(PreToolRegistry, 'discover', return_value=[adv_gate]), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(failfast_gate, 'evaluate_pre_tool_use_test_failfast', return_value=('failfast blocked', None)):
			denied = RulesServerGate(pay).run()
		self.assertEqual('deny', denied['decision'])
		self.assertEqual([], called)
		self.assertFalse(AdvisoryBus.advisories_path(tdir, 'tk216_ff').exists())
		with patch.object(PreToolRegistry, 'discover', return_value=[adv_gate]), patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(failfast_gate, 'evaluate_pre_tool_use_test_failfast', return_value=(None, {'CommandLine': 'pytest -x tests/1.py'})):
			ok = RulesServerGate(pay).run()
		self.assertEqual('allow', ok['decision'])
		self.assertEqual([1], called)
		self.assertEqual({'CommandLine': 'pytest -x tests/1.py'}, ok['overwrite'])
		self.assertIn('[HARNESS HINT]', ok['reason'])
		self.assertEqual(1, len(AdvisoryBus.advisories_path(tdir, 'tk216_ff').read_text(encoding='utf-8').splitlines()))
	# 2026-12-31
	# "Defer PreToolUse advisory flush across RulesServerGate fail-fast":
	# https://github.com/dmitry-ai/harness/issues/1519
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		tdir = self._TMP / 't8_turns'
		tdir.mkdir(exist_ok=True)
		called: list[int] = []
		item = {'hint': 'once only', 'on_allow': lambda: called.append(1), 'override_reason': 'k8', 'rule_id': 'W3A1-DEDUP'}
		pay = {'conversationId': '44444444-1111-4111-8111-111111111111', 'cwd': str(self._TMP)}
		bind = {'canon_root': self._TMP, 'log_file': None, 'rows': [], 'session_id': pay['conversationId'], 'turn_id': 'ag-8', 'turn_key': 'tk216_dedup', 'turns_dir': tdir}
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			r1 = PreToolRegistry.flush_deferred_advisories({'decision': 'allow'}, {'advisories': [item], 'advisory_payload': pay})
			r2 = PreToolRegistry.flush_deferred_advisories({'decision': 'allow'}, {'advisories': [item], 'advisory_payload': pay})
		self.assertIn('[HARNESS HINT]', r1['reason'])
		self.assertNotIn('reason', r2)
		self.assertEqual([1], called)
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=None):
			r3 = PreToolRegistry.flush_deferred_advisories({'decision': 'allow'}, {'advisories': [item], 'advisory_payload': pay})
		self.assertIn('[HARNESS HINT]', r3['reason'])
		self.assertEqual([1, 1], called)
	# 2026-12-31 "Add per-item dedupe_key support in AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1560
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		tdir = self._TMP / 't9_dedupe'
		tdir.mkdir(exist_ok=True)
		pay = {'conversationId': '55555555-1111-4111-8111-111111111111', 'cwd': str(self._TMP)}
		bind = {'canon_root': self._TMP, 'log_file': None, 'rows': [], 'session_id': pay['conversationId'], 'turn_id': 'ag-9', 'turn_key': 'tk216_dk', 'turns_dir': tdir}
		i1 = {'dedupe_key': 'a.py:111', 'hint': 'first file', 'rule_id': 'CODE-SIZE-RATCHET-GATE'}
		i2 = {'dedupe_key': 'b.py:222', 'hint': 'second file', 'rule_id': 'CODE-SIZE-RATCHET-GATE'}
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			r1 = PreToolRegistry.flush_deferred_advisories({'decision': 'allow'}, {'advisories': [i1], 'advisory_payload': pay})
			r2 = PreToolRegistry.flush_deferred_advisories({'decision': 'allow'}, {'advisories': [i1], 'advisory_payload': pay})
			r3 = PreToolRegistry.flush_deferred_advisories({'decision': 'allow'}, {'advisories': [i2], 'advisory_payload': pay})
		self.assertIn('first file', r1.get('reason') or '')
		self.assertNotIn('reason', r2)
		self.assertIn('second file', r3.get('reason') or '')
	# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1565
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		wt, tdir = (self._TMP / 't10_wt', self._TMP / 't10_turns')
		(wt / 'scripts').mkdir(parents=True, exist_ok=True)
		tdir.mkdir(exist_ok=True)
		(wt / '.git').write_text('gitdir: /repo/.git/worktrees/t10_wt\n', encoding='utf-8')
		src = ''.join((f'def f{i}(a, b, c, d, e):\n\treturn a\n' for i in range(4)))
		with patch.object(Enforcement, 'git_head_text', return_value=None):
			res = CodeSizePreToolGate().check('write_file', {'Content': src, 'Path': str(wt / 'scripts/m.py')}, {'cwd': str(wt)})
		self.assertIsInstance(res, dict)
		adv = res['advisory']
		self.assertEqual(('allow', CodeSizePreToolGate.NAME), (res['decision'], adv['rule_id']))
		self.assertTrue(all((f'f{i}' in adv['hint'] for i in range(4))), adv['hint'])
		self.assertEqual(CodeSizeChecker.violation_signature('scripts/m.py', CodeSizeChecker('scripts/m.py', src).check()), adv['dedupe_key'])
		bind = {'canon_root': self._TMP, 'log_file': None, 'rows': [], 'session_id': 'cid10', 'turn_id': 'ag-10', 'turn_key': 'tk216_s2b', 'turns_dir': tdir}
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind):
			r1 = PreToolRegistry.flush_deferred_advisories({'decision': 'allow'}, {'advisories': [adv], 'advisory_payload': {'cwd': str(wt)}})
			r2 = PreToolRegistry.flush_deferred_advisories({'decision': 'allow'}, {'advisories': [adv], 'advisory_payload': {'cwd': str(wt)}})
		self.assertTrue(('f3' in (r1.get('reason') or '')) and ('reason' not in r2))
	# 2026-12-31 "Route linked-worktree CodeSizePreToolGate checks through AdvisoryBus":
	# https://github.com/dmitry-ai/harness/issues/1565
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		wt, main_repo = (self._TMP / 't11_wt', self._TMP / 't11_main')
		(wt / 'scripts').mkdir(parents=True, exist_ok=True)
		(main_repo / '.git').mkdir(parents=True, exist_ok=True)
		(main_repo / 'scripts').mkdir(parents=True, exist_ok=True)
		(wt / '.git').write_text('gitdir: /repo/.git/worktrees/t11_wt\n', encoding='utf-8')
		src = ''.join((f'def f{i}(a, b, c, d, e):\n\treturn a\n' for i in range(4)))
		gate = CodeSizePreToolGate()
		with patch.object(Enforcement, 'git_head_text', return_value=None):
			self.assertIsInstance(gate.check('write_file', {'Content': src, 'Path': str(main_repo / 'scripts/m.py')}, {'cwd': str(main_repo)}), str)
			self.assertIsInstance(gate.check('write_file', {'Content': 'def broken(:\n', 'Path': str(wt / 'scripts/b.py')}, {'cwd': str(wt)}), str)
			self.assertIsInstance(gate.check('write_file', {'Content': 'def f():\n\treturn UNDEF_NAME\n', 'Path': str(wt / 'scripts/u.py')}, {'cwd': str(wt)}), str)
			self.assertIsNone(gate.check('write_file', {'Content': 'def ok(x):\n\treturn x\n', 'Path': str(wt / 'scripts/ok.py')}, {'cwd': str(wt)}))
	# 2026-12-31
	# "Rewrite compatible legacy PowerShell calls to pwsh in PreToolUse":
	# https://github.com/dmitry-ai/harness/issues/1513
	# @used-by :meth:`T216.t1()`
	# @used-by :meth:`T216.t2()`
	# @used-by :meth:`T216.t3()`
	@staticmethod
	def _join(*parts: str) -> str:
		return ' '.join(parts)