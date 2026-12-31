# 2026-12-31 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Command.CommandParser import CommandParser
from Df.Harness.Command.ShellCallNormalizer import ShellCallNormalizer
from Df.Harness.Gate.ActiveTurnPointer import ActiveTurnPointer
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.OnDemandRuleReadGate import OnDemandRuleReadGate
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.RuleReadWindowStore import RuleReadWindowStore
from Df.Harness.Gate.StallCircuitGate import StallCircuitGate
from Df.Harness.Gate.TurnTelemetryRecorder import TurnTelemetryRecorder
from Df.Harness.Hook.AdvisoryBus import AdvisoryBus
from Df.Harness.Hook.RulesServerGate import RulesServerGate
from Df.Harness.Issue.IssueFirstPreToolEvaluator import IssueFirstPreToolEvaluator
from Df.Harness.Issue.IssueFirstPreToolReceipt import IssueFirstPreToolReceipt
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from Df.Harness.Tdd.CommandInspector import CommandInspector
from agent_tools import failfast_gate, path_registry
from agent_tools.gates import on_demand_rule_read as odr_gate
import atexit
import json
import shutil
import tempfile
import unittest
# 2026-12-31
# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
# https://github.com/dmitry-ai/harness/issues/1520
class T217(unittest.TestCase):
	_CHILD = '22222222-3333-4444-8555-666666666217'
	_CID = '11111111-2222-4333-8444-555555555217'
	_ONLY_GATE = [g for g in PreToolRegistry.discover(tool_name='write_file') if 'agent_tools.gates.on_demand_rule_read' == g['module']]
	_TMP = Path(tempfile.mkdtemp(prefix='df_t217_')).resolve()
	_WARM = (AppRegistry, CodeClassifier, CommandInspector, CommandParser, GateEnforcementPolicy, IssueFirstPreToolEvaluator, IssueFirstPreToolReceipt, StageAdapter, StallCircuitGate, TurnTelemetryRecorder, path_registry)
	atexit.register(shutil.rmtree, _TMP, True)
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		self.assertTrue(ShellCallNormalizer.SHELL_TOOLS <= OnDemandRuleReadGate.TOOLS)
		self.assertTrue(ShellCallNormalizer.SHELL_TOOLS <= odr_gate.TOOLS)
		self.assertTrue(ShellCallNormalizer.SHELL_TOOLS <= odr_gate._SHELL_TOOLS)
		self.assertTrue(ShellCallNormalizer.SHELL_TOOLS <= PreToolRegistry.BUILTIN_TOOLS_MANIFEST['on_demand_rule_read'])
		proj, prim, bind = self._seed('t1')
		pay = {'conversationId': self._CID, 'cwd': str(proj)}
		self.assertTrue(odr_gate._should_delegate('exec', {'cmd': 'echo x > scripts/b.py'}, pay))
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(OnDemandRuleReadGate, 'resolve_primary', return_value=prim):
			res = OnDemandRuleReadGate.check_pre_tool('write_file', {'Content': 'x = 1\n', 'Path': str(proj / 'scripts/a.py')}, pay, primary=prim)
			res_ex = odr_gate.check('exec', {'cmd': 'echo x > scripts/b.py'}, pay)
		self.assertIsInstance(res, dict)
		self.assertIsInstance(res_ex, dict)
		self.assertEqual('allow', res['decision'])
		self.assertEqual('primary:0:rules/11-code-formatting.md', res['advisory']['override_reason'])
		self.assertIn('CODE-1', res['reason'])
		self.assertTrue(callable(res['advisory']['on_allow']))
		self.assertFalse(OnDemandRuleReadGate.has_rule_read(bind['turns_dir'], bind['turn_key'], 'rules/11-code-formatting.md', watermark=0))
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		proj, prim, bind = self._seed('t2', with_demo=True)
		pay = {'conversationId': self._CID, 'cwd': str(proj)}
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(OnDemandRuleReadGate, 'resolve_primary', return_value=prim), patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE):
			r1 = PreToolRegistry().run('write_file', {'Content': 'x = 1\n', 'Path': str(proj / 'scripts/a.py')}, pay, record_stall=False)
			r2 = PreToolRegistry().run('write_file', {'Content': 'x = 2\n', 'Path': str(proj / 'scripts/a.py')}, pay, record_stall=False)
			r3 = PreToolRegistry().run('exec', {'cmd': 'python harness.py demo-push'}, pay, record_stall=False)
		self.assertEqual('allow', r1['decision'])
		self.assertIn('[HARNESS HINT]', r1['reason'])
		self.assertNotIn('advisory', r1)
		self.assertTrue(OnDemandRuleReadGate.has_rule_read(bind['turns_dir'], bind['turn_key'], 'rules/11-code-formatting.md', watermark=0))
		self.assertEqual({'decision': 'allow'}, r2)
		self.assertIn('25-demo-deploy.md', r3['reason'])
		self.assertTrue(OnDemandRuleReadGate.has_rule_read(bind['turns_dir'], bind['turn_key'], 'apps/demo/rules/25-demo-deploy.md', watermark=0))
		self.assertEqual(2, len(AdvisoryBus.advisories_path(bind['turns_dir'], bind['turn_key']).read_text(encoding='utf-8').splitlines()))
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		proj, prim, bind = self._seed('t3')
		tgt = (proj / 'scripts/a.py').as_posix()
		pay = {'conversationId': self._CID, 'cwd': str(proj), 'toolCall': {'args': {'cmd': f'echo x > {tgt} && pytest tests/1.py'}, 'name': 'exec'}}
		down = {'check': lambda _n, _a, _p: 'downstream blocked', 'module': 'x.down', 'name': 'DOWN-GATE', 'priority': 125, 'tools': frozenset({'run_command'})}
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(OnDemandRuleReadGate, 'resolve_primary', return_value=prim):
			with patch.object(PreToolRegistry, 'discover', return_value=[*self._ONLY_GATE, down]):
				d1 = PreToolRegistry().run('exec', {'cmd': f'echo x > {tgt}'}, pay, record_stall=False)
			with patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE), patch.object(failfast_gate, 'evaluate_pre_tool_use_test_failfast', return_value=('failfast blocked', None)):
				d2 = RulesServerGate(pay).run()
			self.assertEqual(('deny', 'deny'), (d1['decision'], d2['decision']))
			self.assertFalse(AdvisoryBus.advisories_path(bind['turns_dir'], bind['turn_key']).exists())
			self.assertFalse(OnDemandRuleReadGate.has_rule_read(bind['turns_dir'], bind['turn_key'], 'rules/11-code-formatting.md', watermark=0))
			with patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE), patch.object(failfast_gate, 'evaluate_pre_tool_use_test_failfast', return_value=(None, None)):
				ok = RulesServerGate(pay).run()
		self.assertEqual('allow', ok['decision'])
		self.assertIn('[HARNESS HINT]', ok['reason'])
		self.assertTrue(OnDemandRuleReadGate.has_rule_read(bind['turns_dir'], bind['turn_key'], 'rules/11-code-formatting.md', watermark=0))
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		from Df.Harness.lib import storage
		proj, prim, bind = self._seed('t4')
		pay = {'conversationId': self._CID, 'cwd': str(proj)}
		store = RuleReadWindowStore(bind['turns_dir'], bind['turn_key'])
		locks: list[str] = []
		orig_lock = storage.dfh_locked
		with patch.object(storage, 'dfh_locked', side_effect=lambda p, timeout=30.0: (locks.append(str(p)), orig_lock(p, timeout=timeout))[1]):
			self.assertTrue(store.record_reads(['rules/11-code-formatting.md', 'apps/magento/rules/20-magento-boundaries.md'], watermark=0))
		self.assertEqual(1, len(locks))
		self.assertTrue(store.has_read('rules/11-code-formatting.md', watermark=0) and store.has_read('apps/magento/rules/20-magento-boundaries.md', watermark=0))
		(bind['turns_dir'] / f"{bind['turn_key']}-checkpoint-recovery.json").write_text(json.dumps({'covered_checkpoint_step': 42}), encoding='utf-8')
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=bind), patch.object(OnDemandRuleReadGate, 'resolve_primary', return_value=prim), patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE):
			post = PreToolRegistry().run('write_file', {'Content': 'x = 1\n', 'Path': str(proj / 'scripts/a.py')}, pay, record_stall=False)
		self.assertEqual('allow', post['decision'])
		self.assertIn('[HARNESS HINT]', post['reason'])
		self.assertTrue(store.has_read('rules/11-code-formatting.md', watermark=42))
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		proj, prim, bind = self._seed('t5')
		c_bind = {**bind, 'actor_id': self._CHILD, 'is_child': True, 'session_id': self._CHILD}
		c_pay = {'conversationId': self._CHILD, 'cwd': str(proj)}
		with patch.object(ActiveTurnPointer, 'resolve_turn_context', return_value=None), patch.object(RuleReadWindowStore, 'resolve_actor_binding', return_value=c_bind), patch.object(OnDemandRuleReadGate, 'resolve_primary', return_value=prim), patch.object(PreToolRegistry, 'discover', return_value=self._ONLY_GATE):
			raw = OnDemandRuleReadGate.check_pre_tool('write_file', {'Content': 'x = 1\n', 'Path': str(proj / 'scripts/c.py')}, c_pay, primary=prim)
			r1 = PreToolRegistry().run('write_file', {'Content': 'x = 1\n', 'Path': str(proj / 'scripts/c.py')}, c_pay, record_stall=False)
			r2 = PreToolRegistry().run('write_file', {'Content': 'x = 2\n', 'Path': str(proj / 'scripts/c.py')}, c_pay, record_stall=False)
		self.assertEqual(f'child:{self._CHILD}:0:rules/11-code-formatting.md', raw['advisory']['override_reason'])
		self.assertIn('[HARNESS HINT]', r1['reason'])
		self.assertEqual({'decision': 'allow'}, r2)
		self.assertTrue(RuleReadWindowStore.from_binding(c_bind).has_read('rules/11-code-formatting.md', watermark=0))
		self.assertFalse(OnDemandRuleReadGate.has_rule_read(bind['turns_dir'], bind['turn_key'], 'rules/11-code-formatting.md', watermark=0))
	# 2026-12-31
	# "Convert OnDemandRuleReadGate to atomic advisory auto-credit":
	# https://github.com/dmitry-ai/harness/issues/1520
	# @used-by :meth:`T217.t1()`
	# @used-by :meth:`T217.t2()`
	# @used-by :meth:`T217.t3()`
	# @used-by :meth:`T217.t4()`
	# @used-by :meth:`T217.t5()`
	@classmethod
	def _seed(cls, name: str, *, with_demo: bool=False) -> tuple[Path, Path, dict]:
		base = cls._TMP / name
		proj, prim = (base / 'proj', base / 'prim')
		tdir = proj / 'ꘖ/data/turns'
		for d in (tdir, prim / 'rules', proj / 'scripts'):
			d.mkdir(parents=True, exist_ok=True)
		(prim / 'rules/11-code-formatting.md').write_text('---\ntrigger: model_decision\ndescription: "Code"\n---\n# Code\n## CODE-1\nTabs.\n## CODE-4\n300 SLOC.\n', encoding='utf-8', newline='\n')
		if with_demo:
			(prim / 'apps/demo/rules').mkdir(parents=True, exist_ok=True)
			(prim / 'apps/demo/app.json').write_text(json.dumps({'deploy_rules': ['rules/25-demo-deploy.md'], 'deploy_subcommands': ['demo-push'], 'id': 'demo', 'rules': ['rules/25-demo-deploy.md']}), encoding='utf-8')
			(prim / 'apps/demo/rules/25-demo-deploy.md').write_text('---\ntrigger: model_decision\ndescription: "Deploy"\n---\n# Deploy\n## DEMO-1\nSafe.\n', encoding='utf-8', newline='\n')
		tk = f'tk217_{name}'
		return (proj, prim, {'canon_root': proj, 'log_file': None, 'rows': [], 'session_id': cls._CID, 'turn_id': f'ag-{cls._CID}-1', 'turn_key': tk, 'turns_dir': tdir})