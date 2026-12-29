# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.App.AppWriteContentProjector import AppWriteContentProjector
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from Df.Harness.Gate.RulesBudgetGate import RulesBudgetGate
from Df.Harness.Gate.RulesBudgetPolicy import RulesBudgetPolicy
from Df.Harness.Gate.RulesManifest import RulesManifest
from Df.Harness.lib import hook_budget_ops
from Df.Harness.lib.rule_splitter import DEFAULT_MAX_MAP_BYTES
from agent_tools.gates import rules_budget, rules_semantic_ratchet
from agent_tools.links import validate_content
from agent_tools.rules_audit import audit_rules
from agent_tools.rules_audit_checks import check_budget_smells
from agent_tools.rules_manifest import validate_shared_rules_for_doctor
import importlib
import json
import tempfile
import unittest
# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
class T47(unittest.TestCase):
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	_RULE_TOOLS = frozenset({'apply_patch', 'edit', 'edit_file', 'multi_replace_file_content', 'patch', 'replace_file_content', 'write', 'write_file', 'write_to_file'})
	_WARM_MD = validate_content('# Rule\n', local_anchors=True, readable_links=True)
	_WARM_MODS = tuple((importlib.import_module(m) for m in ('Df.Core.lib.git', 'Df.Harness.App.AppRegistry', 'Df.Harness.Gate.LegacyPowerShellGate', 'Df.Harness.Gate.RuleSemanticRatchet', 'Df.Harness.Tdd.Enforcement', 'agent_tools.repo_link_gate', 'agent_tools.runtime')))
	_WT = Path(__file__).resolve().parents[2]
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
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			base = Path(td).resolve()
			prim, gate = (self._seed_primary(base), RulesBudgetGate())
			r0 = prim / 'rules/00-scope.md'
			r0.write_bytes(b'---\r\ntrigger: always_on\r\ndescription: "S"\r\n---\r\n# S\r\nALPHA\r\nBETA\r\n')
			self.assertIn('PER_FILE_BUDGET', str(gate.check('write_file', {'Content': self._rule_md('always_on', 4600), 'Path': 'rules/00-scope.md'}, {'cwd': str(prim)}) or ''))
			self.assertIn('PER_FILE_BUDGET', str(gate.check('edit_file', {'Edits': [{'Replacement': 'A' * 2400, 'Target': 'ALPHA'}, {'Replacement': 'B' * 2400, 'Target': 'BETA'}], 'Path': 'rules/00-scope.md'}, {'cwd': str(prim)}) or ''))
			self.assertIn('PER_FILE_BUDGET', str(gate.check('edit_file', {'Path': 'rules/00-scope.md', 'Replacement': 'X' * 4600, 'Target': 'ALPHA\nBETA'}, {'cwd': str(prim)}) or ''))
			for idx in range(1, 7):
				(prim / f'rules/0{idx}-r.md').write_text(self._rule_md('always_on', 4200), encoding='utf-8', newline='\n')
			self.assertIn('AGGREGATE_ALWAYS_ON', str(gate.check('edit_file', {'Path': 'rules/00-scope.md', 'Replacement': 'ALPHA2', 'Target': 'ALPHA'}, {'cwd': str(prim)}) or ''))
			loc = base / 'proj/.agents/rules/90-project.md'
			loc.parent.mkdir(parents=True)
			loc.write_bytes(b'line1\r\n' + (b'z' * 4400) + b'\r\n')
			self.assertIn('90-project.md', str(gate.check('edit_file', {'Path': '.agents/rules/90-project.md', 'Replacement': 'y' * 200, 'Target': 'line1'}, {'cwd': str(base / 'proj')}) or ''))
			self.assertIsNone(gate.check('edit_file', {'Path': str(loc), 'Replacement': 'short', 'Target': 'MISSING_TARGET'}, {'cwd': str(base / 'proj')}))
			self.assertIn('90-project.md', str(gate.check('write_file', {'Append': True, 'Content': 'w' * 200, 'Path': str(loc)}, {'cwd': str(base / 'proj')}) or ''))
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		self.assertEqual(self._RULE_TOOLS, RulesBudgetGate.TOOLS)
		self.assertEqual(self._RULE_TOOLS, rules_budget.TOOLS)
		self.assertEqual(self._RULE_TOOLS, rules_semantic_ratchet.TOOLS)
		self.assertEqual(self._RULE_TOOLS, PreToolRegistry.BUILTIN_TOOLS_MANIFEST['rules_budget'])
		self.assertEqual(self._RULE_TOOLS, PreToolRegistry.BUILTIN_TOOLS_MANIFEST['rules_semantic_ratchet'])
		with tempfile.TemporaryDirectory() as td:
			prim, gate = (self._seed_primary(Path(td).resolve()), RulesBudgetGate())
			r0 = prim / 'rules/00-scope.md'
			r0.write_text('---\ntrigger: always_on\ndescription: "S"\n---\n# S\n## SCOPE-1\nKeep `alpha_tok` and `beta_tok` intact.\n', encoding='utf-8', newline='\n')
			self.assertIn('PER_FILE_BUDGET', str(gate.check('write', {'content': self._rule_md('always_on', 4600), 'filePath': 'rules/00-scope.md'}, {'cwd': str(prim)}) or ''))
			self.assertIn('PER_FILE_BUDGET', str(gate.check('write_to_file', {'CodeContent': self._rule_md('always_on', 4600), 'TargetFile': 'rules/00-scope.md'}, {'cwd': str(prim)}) or ''))
			self.assertIn('PER_FILE_BUDGET', str(gate.check('replace_file_content', {'EndLine': 7, 'ReplacementContent': 'Z' * 4600, 'StartLine': 7, 'TargetContent': 'Keep `alpha_tok`', 'TargetFile': 'rules/00-scope.md'}, {'cwd': str(prim)}) or ''))
			self.assertIn('PER_FILE_BUDGET', str(gate.check('multi_replace_file_content', {'ReplacementChunks': [{'EndLine': 7, 'ReplacementContent': 'X' * 2400, 'StartLine': 7, 'TargetContent': '`alpha_tok`'}, {'EndLine': 7, 'ReplacementContent': 'Y' * 2400, 'StartLine': 7, 'TargetContent': '`beta_tok`'}], 'TargetFile': 'rules/00-scope.md'}, {'cwd': str(prim)}) or ''))
			self.assertIn('PER_FILE_BUDGET', str(gate.check('edit', {'filePath': 'rules/00-scope.md', 'newString': 'Q' * 4600, 'oldString': 'Keep `alpha_tok`'}, {'cwd': str(prim)}) or ''))
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			prim = self._seed_primary(Path(td).resolve())
			r0 = prim / 'rules/00-scope.md'
			r0.write_text('---\ntrigger: always_on\ndescription: "S"\n---\n# S\n## SCOPE-1\nKeep `alpha_tok` and `beta_tok` intact.\n', encoding='utf-8', newline='\n')
			ap = '*** Begin Patch\n*** Update File: rules/00-scope.md\n@@\n-Keep `alpha_tok` and `beta_tok` intact.\n+Keep `alpha_tok` intact.\n*** End Patch\n'
			self.assertIn('RULES-SEMANTIC-RATCHET', str(rules_semantic_ratchet.check('apply_patch', {'input': ap}, {'cwd': str(prim)}) or ''))
			gnu = '--- a/rules/00-scope.md\n+++ b/rules/00-scope.md\n@@ -7,1 +7,1 @@\n-Keep `alpha_tok` and `beta_tok` intact.\n+Keep `alpha_tok` intact.\n'
			self.assertIn('RULES-SEMANTIC-RATCHET', str(rules_semantic_ratchet.check('patch', {'diff': gnu}, {'cwd': str(prim)}) or ''))
			mv = '*** Begin Patch\n*** Update File: rules/00-scope.md\n*** Move to: rules/00-moved.md\n@@\n-Keep `alpha_tok` and `beta_tok` intact.\n+Moved.\n*** End Patch\n'
			mv_ed = AppWriteContentProjector.project_tool_edits('apply_patch', {'input': mv}, {'cwd': str(prim)}, strict=True)
			self.assertEqual([(r0.resolve(), '', True), ((prim / 'rules/00-moved.md').resolve(), r0.read_text(encoding='utf-8').replace('Keep `alpha_tok` and `beta_tok` intact.', 'Moved.'), True)], mv_ed)
			del_p = '*** Begin Patch\n*** Delete File: rules/00-scope.md\n*** End Patch\n'
			self.assertEqual([(r0.resolve(), '', True)], AppWriteContentProjector.project_tool_edits('apply_patch', {'input': del_p}, {'cwd': str(prim)}, strict=True))
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			prim = self._seed_primary(Path(td).resolve())
			r0 = prim / 'rules/00-scope.md'
			r0.write_text('---\ntrigger: always_on\ndescription: "S"\n---\n# S\n## SCOPE-1\nKeep *** bold *** and `a1` and `b1`.\n--blocked-report\n', encoding='utf-8', newline='\n')
			rm_flag = '*** Begin Patch\n*** Update File: rules/00-scope.md\n@@\n Keep *** bold *** and `a1` and `b1`.\n---blocked-report\n*** End Patch\n'
			ed_f = AppWriteContentProjector.project_tool_edits('apply_patch', {'input': rm_flag}, {'cwd': str(prim)}, strict=True)
			self.assertTrue(ed_f[0][2] and ('--blocked-report' not in (ed_f[0][1] or '')))
			gnu_star = '--- a/rules/00-scope.md\n+++ b/rules/00-scope.md\n@@ -7,2 +7,1 @@\n Keep *** bold *** and `a1` and `b1`.\n---blocked-report\n'
			ed_g = AppWriteContentProjector.project_tool_edits('patch', {'diff': gnu_star}, {'cwd': str(prim)}, strict=True)
			self.assertTrue(bool(ed_g) and ed_g[0][2] and ('--blocked-report' not in (ed_g[0][1] or '')))
			bad_mv = '*** Begin Patch\n*** Update File: rules/00-scope.md\n*** Move to: rules/00-moved.md\n@@\n-NONEXISTENT\n+X\n*** End Patch\n'
			self.assertEqual([(r0.resolve(), None, False), ((prim / 'rules/00-moved.md').resolve(), None, False)], AppWriteContentProjector.project_tool_edits('apply_patch', {'input': bad_mv}, {'cwd': str(prim)}, strict=True))
			chunks = [{'EndLine': 7, 'ReplacementContent': '`a1`\nline2\n', 'StartLine': 7, 'TargetContent': '`a1`'}, {'EndLine': 7, 'ReplacementContent': '`b2`', 'StartLine': 7, 'TargetContent': '`b1`'}]
			ed_m = AppWriteContentProjector.project_tool_edits('multi_replace_file_content', {'ReplacementChunks': chunks, 'TargetFile': 'rules/00-scope.md'}, {'cwd': str(prim)}, strict=True)
			self.assertTrue(ed_m[0][2] and ('`b2`' in (ed_m[0][1] or '')))
			self.assertTrue(AppWriteContentProjector.might_touch_shared_rule('write_file', {'DirectoryPath': str(prim / 'rules'), 'Path': '00-scope.md'}, {}))
			self.assertTrue(AppWriteContentProjector.might_touch_shared_rule('apply_patch', {'input': '*** Begin Patch\n*** Update File: 00-scope.md\n*** End Patch', 'workdir': str(prim / 'rules')}, {}))
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		with tempfile.TemporaryDirectory() as td:
			prim, gate = (self._seed_primary(Path(td).resolve()), RulesBudgetGate())
			for idx in range(1, 6):
				(prim / f'rules/0{idx}-r.md').write_text(self._rule_md('always_on', 4400), encoding='utf-8', newline='\n')
			(prim / 'rules/00-scope.md').write_text(self._rule_md('always_on', 1800), encoding='utf-8', newline='\n')
			grow2 = '*** Begin Patch\n*** Update File: rules/00-scope.md\n@@\n # Rule\n+' + ('a' * 200) + '\n*** Update File: rules/01-r.md\n@@\n # Rule\n+' + ('b' * 100) + '\n*** End Patch\n'
			self.assertIn('AGGREGATE_ALWAYS_ON', str(gate.check('apply_patch', {'input': grow2}, {'cwd': str(prim)}) or ''))
			mv_same = '*** Begin Patch\n*** Update File: rules/01-r.md\n*** Move to: rules/09-renamed.md\n@@\n # Rule\n*** End Patch\n'
			self.assertIsNone(gate.check('apply_patch', {'input': mv_same}, {'cwd': str(prim)}))
			grant = TurnAspectPolicy(grants={'gate.rules_budget': frozenset({'rule_file'})}, policy_sha256='g-rb1')
			from unittest.mock import patch
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=grant):
				self.assertTrue(PreToolRegistry._PreToolRegistry__allowed_by_policy({'cwd': str(prim)}, 'rules_budget', [], tool_name='write', tool_args={'content': 'x', 'filePath': 'rules/00-scope.md'}))
				self.assertTrue(PreToolRegistry._PreToolRegistry__allowed_by_policy({'cwd': str(prim)}, 'rules_budget', [], tool_name='apply_patch', tool_args={'input': grow2}))
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :mod:`unittest`
	def t14(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			prim, gate = (self._seed_primary(Path(td).resolve()), RulesBudgetGate())
			(prim / 'docs').mkdir()
			(prim / 'docs/ex.md').write_text('a\n*** End Patch\nb\n', encoding='utf-8', newline='\n')
			cx_ctx = '*** Begin Patch\n*** Update File: docs/ex.md\n@@\n a\n *** End Patch\n-b\n+c\n*** Add File: rules/99-huge.md\n+' + self._rule_md('always_on', 4800).replace('\n', '\n+') + '\n*** End Patch\n'
			self.assertIn('PER_FILE_BUDGET', str(gate.check('apply_patch', {'input': cx_ctx}, {'cwd': str(prim)}) or ''))
			(prim / 'rules/00-scope.md').write_text('---\ntrigger: always_on\ndescription: "S"\n---\n# S\n-- old-opt\nend\n', encoding='utf-8', newline='\n')
			gnu_h = '--- a/rules/00-scope.md\n+++ b/rules/00-scope.md\n@@ -6,2 +6,3 @@\n--- old-opt\n+++ new-opt\n+' + ('z' * 4800) + '\n end\n'
			self.assertIn('PER_FILE_BUDGET', str(gate.check('patch', {'diff': gnu_h}, {'cwd': str(prim)}) or ''))
			(prim / 'pub').mkdir()
			(prim / 'pub/draft.txt').write_text('!/vendor/third/pkg/Evil.php\n', encoding='utf-8', newline='\n')
			mv_gi = '*** Begin Patch\n*** Update File: pub/draft.txt\n*** Move to: .gitignore\n@@\n !/vendor/third/pkg/Evil.php\n+# note\n*** End Patch\n'
			secs = AppWriteContentProjector.extract_patch_sections({'input': mv_gi}, prim, lambda rel, b: (b / rel).resolve())
			raw_gi, base_gi = AppWriteContentProjector.compute_content('apply_patch', {'input': mv_gi}, str(prim / '.gitignore'), patch_section=secs[1])
			self.assertTrue(None is base_gi and ('!/vendor/third/pkg/Evil.php' in (raw_gi or '')))
			add_ov = '*** Begin Patch\n*** Add File: pub/draft.txt\n+fresh\n*** End Patch\n'
			add_s = AppWriteContentProjector.extract_patch_sections({'input': add_ov}, prim, lambda rel, b: (b / rel).resolve())
			self.assertEqual(('fresh', '!/vendor/third/pkg/Evil.php\n'), AppWriteContentProjector.compute_content('apply_patch', {'input': add_ov}, str(prim / 'pub/draft.txt'), patch_section=add_s[0]))
	# 2026-12-27
	# "Consolidate cross-platform rule-edit projection in AppWriteContentProjector":
	# https://github.com/dmitry-ai/harness/issues/1071
	# @used-by :mod:`unittest`
	def t15(self) -> None:
		from Df.Harness.Aspect.StageAdapter import StageAdapter
		from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
		from unittest.mock import patch
		with tempfile.TemporaryDirectory() as td:
			prim = self._seed_primary(Path(td).resolve())
			p_rf = '*** Begin Patch\n*** Update File: rules/00-scope.md\n@@\n # Rule\n*** Add File: vendor/third/pkg/Evil.php\n+<?php\n*** End Patch\n'
			p_cf = '*** Begin Patch\n*** Add File: scripts/foo.py\n+x=1\n*** Update File: rules/00-scope.md\n@@\n # Rule\n*** End Patch\n'
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(grants={'gate.app_aspects': frozenset({'rule_file'})}, policy_sha256='g-a1')):
				self.assertFalse(PreToolRegistry._PreToolRegistry__allowed_by_policy({'cwd': str(prim)}, 'app_aspects', [], tool_name='apply_patch', tool_args={'input': p_rf}))
			with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=TurnAspectPolicy(grants={'gate.rules_budget': frozenset({'rule_file'})}, policy_sha256='g-r1')):
				self.assertTrue(PreToolRegistry._PreToolRegistry__allowed_by_policy({'cwd': str(prim)}, 'rules_budget', [], tool_name='apply_patch', tool_args={'input': p_cf}))
				self.assertTrue(PreToolRegistry._PreToolRegistry__allowed_by_policy({'cwd': str(prim)}, 'rules_budget', [], tool_name='write_file', tool_args={'Content': 'x', 'DirectoryPath': 'rules', 'Path': '00-scope.md'}))
				self.assertTrue(PreToolRegistry._PreToolRegistry__allowed_by_policy({'workspacePaths': [str(prim / 'rules')]}, 'rules_budget', [], tool_name='write_file', tool_args={'Content': 'x', 'Path': '00-scope.md'}))
			self.assertTrue(AppWriteContentProjector.might_touch_shared_rule('write_file', {'DirectoryPath': '.agents/rules', 'Path': '../../rules/00-scope.md'}, {'cwd': str(prim)}))
			self.assertTrue(AppWriteContentProjector.might_touch_shared_rule('apply_patch', {'input': '*** Begin Patch\n*** Update File: 00-scope.md\n*** End Patch', 'workdir': '../../rules'}, {'cwd': str(prim / '.agents/rules')}))
			self.assertTrue(AppWriteContentProjector.might_touch_shared_rule('write_file', {'Path': 'file:///C:/proj/rules%2F00-scope.md'}, {}))
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`T47._seed_primary()`
	# @used-by :meth:`T47.t10()`
	# @used-by :meth:`T47.t13()`
	# @used-by :meth:`T47.t14()`
	# @used-by :meth:`T47.t2()`
	# @used-by :meth:`T47.t3()`
	# @used-by :meth:`T47.t4()`
	# @used-by :meth:`T47.t5()`
	# @used-by :meth:`T47.t6()`
	# @used-by :meth:`T47.t8()`
	# @used-by :meth:`T47.t9()`
	@staticmethod
	def _rule_md(trigger: str, body_len: int) -> str:
		hdr = f'---\ntrigger: {trigger}\ndescription: "Synthetic rule fixture"\n---\n# Rule\n'
		pad = max(0, body_len - len(hdr.encode('utf-8')))
		return hdr + ('a' * pad)
	# 2026-12-27 "Implement trigger-aware RulesBudgetPolicy for always_on and model_decision rules": https://github.com/dmitry-ai/harness/issues/1002
	# @used-by :meth:`T47.t10()`
	# @used-by :meth:`T47.t11()`
	# @used-by :meth:`T47.t12()`
	# @used-by :meth:`T47.t13()`
	# @used-by :meth:`T47.t14()`
	# @used-by :meth:`T47.t15()`
	# @used-by :meth:`T47.t2()`
	# @used-by :meth:`T47.t3()`
	# @used-by :meth:`T47.t4()`
	# @used-by :meth:`T47.t5()`
	# @used-by :meth:`T47.t6()`
	# @used-by :meth:`T47.t8()`
	# @used-by :meth:`T47.t9()`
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
