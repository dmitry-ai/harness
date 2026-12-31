# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.Checks.TurnStatePerimeterCheck import TurnStatePerimeterCheck
from Df.Harness.Aspect.GateEngine import GateEngine
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.JournalWriteGate import JournalWriteGate
import unittest
# 2026-12-31
# "Retire shell AST perimeter blocking in JournalWriteGate":
# https://github.com/dmitry-ai/harness/issues/1531
class T221(unittest.TestCase):
	_CWD = 'C:/work/proj'
	_WARM = (AspectCatalog.sub_registry(('file3.turn_state_perimeter',)), GateEngine, JournalWriteGate, ShellCallNormalizer, StageAdapter, TurnStatePerimeterCheck)
	# 2026-12-31
	# "Retire shell AST perimeter blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1531
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		jg = JournalWriteGate()
		self.assertEqual(ShellCallNormalizer.SHELL_TOOLS | frozenset({'edit_file', 'write_file'}), JournalWriteGate.TOOLS)
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
			for tool in ('write_file', 'edit_file'):
				for rel in ('ꙮ/≺/1–20/1.md', '🕮/ꙮM/≺/181–200/191.md', 'ꘖ/data/turns/x.json'):
					self.assertIsNotNone(jg.check(tool, {'Path': f'{self._CWD}/{rel}'}, {'cwd': self._CWD}), (tool, rel))
			self.assertIsNone(jg.check('write_file', {'Path': f'{self._CWD}/notes.md'}, {'cwd': self._CWD}))
	# 2026-12-31
	# "Retire shell AST perimeter blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1531
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		jg = JournalWriteGate()
		cases = (('run_command', {'CommandLine': 'python scripts/record_step.py --step 1'}), ('bash', {'command': 'python record_step.py'}), ('exec_command', {'cmd': 'python3 tools/record_step.py'}), ('exec', {'command': 'record_step.py'}), ('shell', {'command': 'python scripts/record_step.py'}))
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
			for tool, args in cases:
				self.assertIn('record_step.py', str(jg.check(tool, args, {'cwd': self._CWD}) or ''), tool)
			self.assertIsNone(jg.check('bash', {'command': 'git rm scripts/record_step.py'}, {'cwd': self._CWD}))
	# 2026-12-31
	# "Retire shell AST perimeter blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1531
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		jg = JournalWriteGate()
		here = "@'\nprint('ꙮ/≺/1–20/1.md')\n'@ | python -"
		cmds = (here, 'Get-Content ꙮ/≺/1–20/1.md', 'echo x > 🕮/ꙮM/≺/1.md', 'echo x > ꘖ/data/turns/a.json', 'bash -lc "cat ꙮ/≺/1–20/1.md"')
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
			for tool, key in (('run_command', 'CommandLine'), ('bash', 'command'), ('exec', 'command')):
				for cmd in cmds:
					self.assertIsNone(jg.check(tool, {key: cmd}, {'cwd': self._CWD}), (tool, cmd))
	# 2026-12-31
	# "Retire shell AST perimeter blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1531
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		chk = TurnStatePerimeterCheck()
		mk_w = lambda t, p: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='code_file', path=p, tool_name=t, repo_root=self._CWD), tool_args={'Path': p})
		mk_s = lambda t, c: StageContext(stage=Stage.PRE_TOOL, target=TargetDescriptor(surface='shell', path='', tool_name=t, repo_root=self._CWD), tool_args={'CommandLine': c})
		for tool in ('write_file', 'edit_file'):
			self.assertEqual(1, len(chk.evaluate(mk_w(tool, f'{self._CWD}/ꘖ/data/turns/active.json'))), tool)
		self.assertEqual((), chk.evaluate(mk_w('write_file', f'{self._CWD}/ꘖ/data/scratch/ok.md')))
		for tool in ('run_command', 'bash', 'exec'):
			self.assertEqual((), chk.evaluate(mk_s(tool, 'echo x > ꘖ/data/turns/a.json')), tool)
	# 2026-12-31
	# "Retire shell AST perimeter blocking in JournalWriteGate":
	# https://github.com/dmitry-ai/harness/issues/1531
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		jg = JournalWriteGate()
		j_args = {'Path': f'{self._CWD}/ꙮ/≺/1–20/1.md'}
		t_args = {'Path': f'{self._CWD}/ꘖ/data/turns/a.json'}
		r_args = {'command': 'python scripts/record_step.py'}
		pol_j = TurnAspectPolicy(grants={'gate.journal_write': frozenset({'any'})}, policy_sha256='j1')
		pol_t = TurnAspectPolicy(grants={'file3.turn_state_perimeter': frozenset({'any'})}, policy_sha256='t1')
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_j):
			self.assertIsNone(jg.check('write_file', j_args, {'cwd': self._CWD}))
			self.assertIsNone(jg.check('bash', r_args, {'cwd': self._CWD}))
		with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=pol_t):
			self.assertIsNotNone(jg.check('write_file', j_args, {'cwd': self._CWD}))
			self.assertIsNone(jg.check('write_file', t_args, {'cwd': self._CWD}))