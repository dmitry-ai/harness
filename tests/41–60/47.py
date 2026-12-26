# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.App.AppRegistry import AppRegistry
from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from Df.Harness.Gate.RulesBudgetGate import RulesBudgetGate
from Df.Harness.Gate.RulesBudgetPolicy import RulesBudgetPolicy
from Df.Harness.Gate.RulesManifest import RulesManifest
from Df.Harness.lib import hook_budget_ops
from Df.Harness.lib.rule_splitter import DEFAULT_MAX_MAP_BYTES
from agent_tools import links, runtime
from agent_tools.rules_audit import audit_rules
from agent_tools.rules_audit_checks import check_budget_smells
from agent_tools.rules_manifest import validate_shared_rules_for_doctor
import json
import tempfile
import unittest
# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
class T47(unittest.TestCase):
	_WT = Path(__file__).resolve().parents[2]
	_WARM = (AppRegistry.aspect_specs_for_apps(('magento',), primary=_WT), AppRegistry.rule_files_for_root(_WT, primary=_WT), hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]), links.validate_file(_WT / 'references/legacy-v1-compatibility.md', local_anchors=True, readable_links=True), runtime.PRIMARY)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`T47._seed_primary()`
	# @used-by :meth:`T47.t2()`
	# @used-by :meth:`T47.t3()`
	# @used-by :meth:`T47.t4()`
	# @used-by :meth:`T47.t5()`
	# @used-by :meth:`T47.t6()`
	# @used-by :meth:`T47.t8()`
	@staticmethod
	def _rule_md(trigger: str, body_len: int) -> str:
		hdr = f'---\ntrigger: {trigger}\ndescription: "Synthetic rule fixture"\n---\n# Rule\n'
		pad = max(0, body_len - len(hdr.encode('utf-8')))
		return hdr + ('a' * pad)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`T47.t2()`
	# @used-by :meth:`T47.t3()`
	# @used-by :meth:`T47.t4()`
	# @used-by :meth:`T47.t5()`
	# @used-by :meth:`T47.t6()`
	# @used-by :meth:`T47.t8()`
	@staticmethod
	def _seed_primary(base: Path) -> Path:
		prim = base / 'prim'
		for d in (prim / 'rules', prim / 'apps/magento/rules', prim / 'skills'):
			d.mkdir(parents=True, exist_ok=True)
		(prim / 'paths.json').write_text('{}\n', encoding='utf-8')
		(prim / 'runtime.json').write_text('{}\n', encoding='utf-8')
		(prim / 'apps/magento/app.json').write_text(json.dumps({'aspects': [], 'entrypoints': {}, 'id': 'magento', 'rules_dir': 'rules', 'schema_version': 1, 'skills_dir': 'skills'}), encoding='utf-8')
		(prim / 'rules/00-scope.md').write_text(T47._rule_md('always_on', 200), encoding='utf-8', newline='\n')
		return prim
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		pol = RulesBudgetPolicy()
		self.assertEqual(4500, pol.max_always_on_file_bytes)
		self.assertEqual(16000, pol.max_model_decision_file_bytes)
		self.assertEqual(24000, pol.max_always_on_bytes)
		self.assertEqual(7000, pol.max_always_on_tokens)
		self.assertEqual(4500, pol.max_local_map_bytes)
		self.assertEqual(16000, pol.max_local_module_bytes)
		self.assertEqual(4500, pol.limit_for_trigger('always_on'))
		self.assertEqual(16000, pol.limit_for_trigger('model_decision'))
		self.assertEqual(4500, pol.limit_for_trigger(''))
		ov = RulesBudgetPolicy.from_overrides(max_file_bytes=3000)
		self.assertEqual(3000, ov.limit_for_trigger('always_on'))
		self.assertEqual(3000, ov.limit_for_trigger('model_decision'))
		ov_d = ov.to_dict()
		self.assertEqual((3000, 3000, 3000), (ov_d['max_file_bytes'], ov_d['max_always_on_file_bytes'], ov_d['max_model_decision_file_bytes']))
		self.assertEqual(16000, pol.to_dict()['max_model_decision_file_bytes'])
		self.assertEqual(4500, DEFAULT_MAX_MAP_BYTES)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			prim = self._seed_primary(Path(td).resolve())
			p0 = prim / 'rules/00-scope.md'
			rep_ok = RulesAuditor(prim, overrides={p0: self._rule_md('always_on', 4400).encode('utf-8')}).audit()
			self.assertTrue(rep_ok['valid'])
			rep_over = RulesAuditor(prim, overrides={p0: self._rule_md('always_on', 4600).encode('utf-8')}).audit()
			self.assertFalse(rep_over['valid'])
			self.assertTrue(any(('PER_FILE_BUDGET' == i['code'] for i in rep_over['issues'])))
			agg_entries = [{'bytes': 4200, 'estimated_tokens': 1200, 'label': f'rules/0{idx}.md', 'name': f'0{idx}.md', 'trigger': 'always_on'} for idx in range(6)]
			codes = {i['code'] for i in RulesAuditChecker.check_budget_smells(agg_entries, [])}
			self.assertIn('AGGREGATE_ALWAYS_ON_BYTES', codes)
			self.assertIn('AGGREGATE_ALWAYS_ON_TOKENS', codes)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim = self._seed_primary(base)
			ws = base / 'ws'
			(ws / '\ua616').mkdir(parents=True)
			(ws / '\ua616/project.json').write_text(json.dumps({'apps': ['magento']}), encoding='utf-8')
			r11, r20 = (prim / 'rules/11-code.md', prim / 'apps/magento/rules/20-magento.md')
			r11.write_text(self._rule_md('model_decision', 200), encoding='utf-8', newline='\n')
			r20.write_text(self._rule_md('model_decision', 200), encoding='utf-8', newline='\n')
			rep_ok = RulesAuditor(prim, workspace=ws, overrides={r11: self._rule_md('model_decision', 12000).encode('utf-8'), r20: self._rule_md('model_decision', 12000).encode('utf-8')}).audit()
			self.assertTrue(rep_ok['valid'])
			self.assertLess(rep_ok['total_always_on_bytes'], 1000)
			rep_bad = RulesAuditor(prim, workspace=ws, overrides={r11: self._rule_md('model_decision', 16500).encode('utf-8')}).audit()
			self.assertFalse(rep_bad['valid'])
			self.assertTrue(any(('PER_FILE_BUDGET' == i['code'] and 'rules/11-code.md' == i['file'] for i in rep_bad['issues'])))
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			prim = self._seed_primary(Path(td).resolve())
			(prim / 'rules/11-code.md').write_text(self._rule_md('model_decision', 12000), encoding='utf-8', newline='\n')
			files, sizes, meta = RulesManifest(prim).validate_for_doctor()
			self.assertEqual(2, len(files))
			self.assertEqual(12000, sizes['11-code.md'])
			self.assertTrue(meta['rules_audit']['valid'])
			(prim / 'rules/00-scope.md').write_text(self._rule_md('always_on', 4600), encoding='utf-8', newline='\n')
			with self.assertRaises(ValueError):
				RulesManifest(prim).validate_for_doctor()
			(prim / 'rules/00-scope.md').write_text(self._rule_md('always_on', 200), encoding='utf-8', newline='\n')
			(prim / 'rules/11-code.md').write_text(self._rule_md('model_decision', 16500), encoding='utf-8', newline='\n')
			with self.assertRaises(ValueError):
				RulesManifest(prim).validate_for_doctor()
			(prim / 'rules/11-code.md').write_text(self._rule_md('model_decision', 200), encoding='utf-8', newline='\n')
			self.assertEqual(2, len(RulesManifest(prim, max_always_on_bytes=None, max_always_on_tokens=None).validate_for_doctor()[0]))
			with self.assertRaises(ValueError):
				RulesManifest(prim, max_always_on_bytes=100).validate_for_doctor()
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim = self._seed_primary(base)
			gate = RulesBudgetGate()
			self.assertIsNone(gate.check('write_file', {'Content': self._rule_md('model_decision', 12000), 'Path': str(prim / 'rules/11-code.md')}))
			self.assertIsNotNone(gate.check('write_file', {'Content': self._rule_md('model_decision', 16500), 'Path': str(prim / 'rules/11-code.md')}))
			self.assertIsNotNone(gate.check('write_file', {'Content': self._rule_md('always_on', 4600), 'Path': str(prim / 'rules/00-scope.md')}))
			app_rule = prim / 'apps/magento/rules/20-magento.md'
			self.assertIsNone(gate.check('write_file', {'Content': self._rule_md('model_decision', 12000), 'Path': str(app_rule)}))
			self.assertIsNotNone(gate.check('write_file', {'Content': self._rule_md('model_decision', 16500), 'Path': str(app_rule)}))
			self.assertIsNotNone(gate.check('write_file', {'Content': self._rule_md('always_on', 4600), 'Path': str(app_rule)}))
			self.assertIsNone(gate.check('write_file', {'Content': 'x' * 4400, 'Path': str(base / 'proj/.agents/rules/90-project.md')}))
			self.assertIsNotNone(gate.check('write_file', {'Content': 'x' * 4600, 'Path': str(base / 'proj/.agents/rules/90-project.md')}))
			loc_mod = str(base / 'proj/.agents/rules/91-topic.md')
			self.assertIsNone(gate.check('write_file', {'Content': self._rule_md('model_decision', 12000), 'Path': loc_mod}))
			self.assertIsNotNone(gate.check('write_file', {'Content': self._rule_md('model_decision', 16500), 'Path': loc_mod}))
			self.assertIsNotNone(gate.check('write_file', {'Content': self._rule_md('always_on', 12000), 'Path': loc_mod}))
			self.assertIsNotNone(gate.check('write_file', {'Content': 'x' * 12000, 'Path': loc_mod}))
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			prim = self._seed_primary(Path(td).resolve())
			(prim / 'rules/11-code.md').write_text(self._rule_md('model_decision', 12000), encoding='utf-8', newline='\n')
			rep = audit_rules(prim)
			self.assertTrue(rep['valid'])
			self.assertEqual(4500, rep['limits']['max_always_on_file_bytes'])
			self.assertEqual(16000, rep['limits']['max_model_decision_file_bytes'])
			_, sizes, _ = validate_shared_rules_for_doctor(prim)
			self.assertEqual(12000, sizes['11-code.md'])
			entries = [{'bytes': 12000, 'estimated_tokens': 3429, 'label': 'rules/11-code.md', 'name': '11-code.md', 'trigger': 'model_decision'}]
			self.assertEqual([], check_budget_smells(entries, []))
			self.assertEqual(1, len(check_budget_smells(entries, [], max_file_bytes=6000)))
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, roots))
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			prim, gate = (self._seed_primary(Path(td).resolve()), RulesBudgetGate())
			self.assertIsNone(gate.check('write_file', {'Content': self._rule_md('always_on', 400), 'Path': str(prim / 'rules/00-scope.md')}))
			self.assertIsNone(gate.check('write_file', {'Content': self._rule_md('always_on', 400), 'Path': str(prim / 'apps/magento/rules/20-magento.md')}))
			for idx in range(1, 7):
				(prim / f'rules/0{idx}-r.md').write_text(self._rule_md('always_on', 4200), encoding='utf-8', newline='\n')
			self.assertIn('AGGREGATE_ALWAYS_ON', str(gate.check('write_file', {'Content': self._rule_md('always_on', 400), 'Path': str(prim / 'apps/magento/rules/20-magento.md')}) or ''))
