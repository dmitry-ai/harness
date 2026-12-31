# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from unittest.mock import patch
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.SubprocessHygienePreToolGate import SubprocessHygienePreToolGate
import unittest
# 2026-12-31
# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
# https://github.com/dmitry-ai/harness/issues/1552
class T228(unittest.TestCase):
	_WARM = (PreToolRegistry.discover(tool_name='bash'), PreToolRegistry().run('bash', {'command': 'echo warm'}, {}, record_stall=False), PreToolRegistry().run('run_command', {'CommandLine': 'echo warm'}, {}, record_stall=False), ShellCallNormalizer, StageAdapter, SubprocessHygienePreToolGate, TurnAspectPolicy)
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		gate = SubprocessHygienePreToolGate()
		self.assertEqual(ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'}), SubprocessHygienePreToolGate.TOOLS)
		for tool, key in (('run_command', 'CommandLine'), ('bash', 'command'), ('exec_command', 'cmd'), ('exec', 'command'), ('shell', 'command')):
			self.assertIsNone(gate.check(tool, {key: 'cmd /c "echo a 2>nul"'}, {}), tool)
			self.assertIsNone(gate.check(tool, {key: 'cmd /k "dir >nul"'}, {}), tool)
			self.assertIsInstance(gate.check(tool, {key: 'cmd /c "echo a >con"'}, {}), str, tool)
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		gate = SubprocessHygienePreToolGate()
		for tool, key, sink in (('run_command', 'CommandLine', '$null'), ('exec_command', 'cmd', '$null'), ('exec', 'command', '$null'), ('shell', 'command', '$null'), ('bash', 'command', '/dev/null')):
			res = gate.check(tool, {key: 'echo a 2>nul'}, {})
			self.assertTrue(isinstance(res, dict) and 'allow' == res.get('decision'), tool)
			self.assertEqual(f'echo a 2>{sink}', res['overwrite'][key], tool)
			self.assertEqual('SUBPROCESS-HYGIENE-GATE', res['advisory']['rule_id'], tool)
		res_multi = gate.check('run_command', {'CommandLine': 'echo a >nul; echo b >> NUL'}, {})
		self.assertTrue(isinstance(res_multi, dict) and 'echo a >$null; echo b >> $null' == res_multi['overwrite']['CommandLine'])
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		gate = SubprocessHygienePreToolGate()
		for cmd in ('echo a > con', 'echo a > prn', 'echo a > aux', 'echo a > com1', 'echo a > lpt9', 'echo a > nul.txt', 'echo a > C:nul', 'echo a > nul:stream', '(echo a >nul)', '& { echo a >nul }', 'bash -c "echo a >nul"'):
			res = gate.check('run_command', {'CommandLine': cmd}, {})
			self.assertTrue(isinstance(res, str) and 'SUBPROCESS-HYGIENE' in res, cmd)
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		gate = SubprocessHygienePreToolGate()
		for cmd, exp in (('echo a &>nul', 'echo a &>/dev/null'), ('echo a &>>nul', 'echo a &>>/dev/null'), ('echo a >|nul', 'echo a >|/dev/null'), ('echo a 2>|nul', 'echo a 2>|/dev/null'), ('echo a >&nul', 'echo a >&/dev/null')):
			res_b = gate.check('bash', {'command': cmd}, {})
			self.assertTrue(isinstance(res_b, dict) and exp == res_b['overwrite']['command'], cmd)
			res_p = gate.check('run_command', {'CommandLine': cmd}, {})
			self.assertIsInstance(res_p, str, cmd)
	# 2026-12-31
	# "Rewrite shell nul redirections in SubprocessHygienePreToolGate":
	# https://github.com/dmitry-ai/harness/issues/1552
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
			pending: dict = {}
			res_b = PreToolRegistry().run('bash', {'command': 'echo a 2>nul'}, {}, record_stall=False, pending_deferrals=pending)
			self.assertTrue('allow' == res_b['decision'] and 'echo a 2>/dev/null' == res_b['overwrite']['command'] and bool(pending.get('advisories')))
			res_b2 = PreToolRegistry().run('bash', {'command': 'echo a &>nul'}, {}, record_stall=False, pending_deferrals={})
			self.assertTrue('allow' == res_b2['decision'] and 'echo a &>/dev/null' == res_b2['overwrite']['command'])
			res_p = PreToolRegistry().run('run_command', {'CommandLine': 'echo a >nul'}, {}, record_stall=False, pending_deferrals={})
			self.assertTrue('allow' == res_p['decision'] and 'echo a >$null' == res_p['overwrite']['CommandLine'])
			self.assertEqual('deny', PreToolRegistry().run('run_command', {'CommandLine': 'echo a > con'}, {}, record_stall=False)['decision'])
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(grants={'gate.subprocess_hygiene': frozenset({'any'})}, policy_sha256='s1')):
			self.assertEqual('allow', PreToolRegistry().run('run_command', {'CommandLine': 'echo a > con'}, {}, record_stall=False)['decision'])