# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from Df.Harness.Aspect.FailfastMutator import FailfastMutator
from Df.Harness.Aspect.Stage import Stage
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.TargetDescriptor import TargetDescriptor
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.FailfastGate import FailfastGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Hook.RulesServerGate import RulesServerGate
import os
import unittest
# 2026-12-31
# "Rewrite compound test commands in FailfastGate": https://github.com/dmitry-ai/harness/issues/1548
class T226(unittest.TestCase):
	_WARM = (FailfastGate, FailfastMutator, PreToolRegistry, RulesServerGate, StageAdapter, TurnAspectPolicy)
	# 2026-12-31
	# "Rewrite compound test commands in FailfastGate": https://github.com/dmitry-ai/harness/issues/1548
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		fg = FailfastGate()
		deny, ov = fg.evaluate('run_command', {'CommandLine': 'cd /tmp/wt && pytest tests/1–20/1.py'})
		self.assertTrue(None is deny and None is not ov)
		self.assertTrue(ov['CommandLine'].startswith('cd /tmp/wt && python ') and 'test-watchdog --timeout 300 pytest -x tests/1–20/1.py' in ov['CommandLine'] and '--timeout=300' not in ov['CommandLine'])
		deny_u, ov_u = fg.evaluate('run_command', {'CommandLine': 'cd /tmp/wt && FOO=1 python -m unittest tests/1–20/1.py'})
		self.assertTrue(None is deny_u and None is not ov_u)
		self.assertTrue(ov_u['CommandLine'].startswith('cd /tmp/wt && FOO=1 python ') and 'test-watchdog --timeout 300 python -m unittest -f tests/1–20/1.py' in ov_u['CommandLine'])
	# 2026-12-31
	# "Rewrite compound test commands in FailfastGate": https://github.com/dmitry-ai/harness/issues/1548
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		fg = FailfastGate()
		self.assertIsNotNone(FailfastGate.missing_failfast_flag('pytest --no-failfast tests/1.py'))
		self.assertIsNone(FailfastGate.missing_failfast_flag('pytest --maxfail=0 tests/1.py'))
		deny, ov = fg.evaluate('run_command', {'CommandLine': 'cd /wt && pytest --maxfail=0 --timeout=60 tests/1.py', 'WaitMsBeforeAsync': 10000})
		self.assertTrue(None is deny and None is ov)
		deny_env, ov_env = fg.evaluate('run_command', {'CommandLine': 'cd /wt && HARNESS_NO_FAILFAST=1 pytest --timeout=45 tests/1.py', 'WaitMsBeforeAsync': 10000})
		self.assertTrue(None is deny_env and None is ov_env)
		for unsafe in ('X=$(pytest tests/1.py)', 'for f in tests/1.py tests/2.py; do pytest $f; done'):
			d_bad, ov_bad = fg.evaluate('run_command', {'CommandLine': unsafe})
			self.assertTrue(None is not d_bad and None is ov_bad, unsafe)
	# 2026-12-31
	# "Rewrite compound test commands in FailfastGate": https://github.com/dmitry-ai/harness/issues/1548
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		mut = FailfastMutator()
		cases = (('run_command', 'CommandLine'), ('bash', 'command'), ('exec_command', 'cmd'), ('exec', 'command'), ('shell', 'command'))
		for tool, key in cases:
			tgt = TargetDescriptor(surface='shell', path='', tool_name=tool)
			ctx = StageContext(stage=Stage.PRE_TOOL, target=tgt, tool_args={key: 'cd /wt && pytest tests/1.py'}, payload={'cwd': 'C:/tmp'})
			err, ov = mut.mutate(Stage.PRE_TOOL, tgt, ctx)
			self.assertTrue(None is err and isinstance(ov, dict) and key in ov, tool)
			self.assertTrue('test-watchdog --timeout 300 pytest -x tests/1.py' in ov[key], tool)
			self.assertEqual('run_command' == tool, 'WaitMsBeforeAsync' in ov, tool)
	# 2026-12-31
	# "Rewrite compound test commands in FailfastGate": https://github.com/dmitry-ai/harness/issues/1548
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with patch.object(PreToolRegistry, 'discover', return_value=[]), patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy.empty()):
			for tool, key in (('run_command', 'CommandLine'), ('bash', 'command'), ('exec_command', 'cmd'), ('exec', 'command'), ('shell', 'command')):
				pay = {'cwd': 'C:/tmp', 'toolCall': {'args': {key: 'echo ok && pytest tests/1.py'}, 'name': tool}}
				res = RulesServerGate(pay).run()
				self.assertEqual('allow', res['decision'], tool)
				self.assertIn(key, res.get('overwrite') or {}, tool)
				self.assertIn('test-watchdog --timeout 300 pytest -x tests/1.py', res['overwrite'][key], tool)
				self.assertEqual('run_command' == tool, 'WaitMsBeforeAsync' in res['overwrite'], tool)
			guarded = RulesServerGate({'cwd': 'C:/tmp', 'toolCall': {'args': {'command': 'pytest -x --timeout=60 tests/1.py'}, 'name': 'bash'}}).run()
			self.assertTrue('allow' == guarded['decision'] and 'overwrite' not in guarded)
	# 2026-12-31
	# "Rewrite compound test commands in FailfastGate": https://github.com/dmitry-ai/harness/issues/1548
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		fg = FailfastGate()
		with TemporaryDirectory() as td:
			wt = Path(td) / 'wt'
			wt.mkdir()
			(wt / '.git').write_text('gitdir: /fake\n', encoding='utf-8')
			with patch.dict(os.environ, {'HARNESS_ADVISED_OVERRIDE': '', 'HARNESS_LAND_VERIFIER': ''}, clear=False):
				deny, _ = fg.evaluate('run_command', {'CommandLine': 'pytest -x --timeout=60 tests'}, cwd=wt)
				self.assertTrue(None is not deny and 'HARNESS_ADVISED_OVERRIDE' in deny and '--force-full-suite' in deny)
				deny_inline, _ = fg.evaluate('run_command', {'CommandLine': 'HARNESS_ADVISED_OVERRIDE=1 pytest -x --timeout=60 tests'}, cwd=wt)
				self.assertIsNone(deny_inline)
			with patch.dict(os.environ, {'HARNESS_ADVISED_OVERRIDE': 'need full pass', 'HARNESS_LAND_VERIFIER': ''}, clear=False):
				deny_env, _ = fg.evaluate('run_command', {'CommandLine': 'pytest -x --timeout=60 tests'}, cwd=wt)
				self.assertIsNone(deny_env)