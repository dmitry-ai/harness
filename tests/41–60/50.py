# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Aspect.AspectCatalog import AspectCatalog
from Df.Harness.Aspect.HarnessGateSpecs import HarnessGateSpecs
from Df.Harness.Aspect.Polarity import Polarity
from Df.Harness.Aspect.StageAdapter import StageAdapter
from Df.Harness.Aspect.TurnAspectPolicy import TurnAspectPolicy
from Df.Harness.Gate.GateEnforcementPolicy import GateEnforcementPolicy
from Df.Harness.Gate.NlParserBanSpecification import NlParserBanSpecification
from Df.Harness.Gate.PreToolRegistry import PreToolRegistry
from Df.Harness.Gate.RuleSemanticRatchet import RuleSemanticRatchet
from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from Df.Harness.Gate.StagedGates import StagedGates
from Df.Harness.Tdd.Enforcement import Enforcement
from Df.Harness.lib import hook_budget_ops
import importlib
import json
import tempfile
import unittest
# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
class T50(unittest.TestCase):
	_BASE_RULE = '---\ntrigger: model_decision\ndescription: "Synthetic code rule"\n---\n# Code\n## CODE-1\nKeep tabs, Yoda comparisons, single return `r`, and zero blank lines across all source files; preserve existing comments and formatting outside the current edit boundary per [style-guide](../references/style.md).  \n## CODE-4\nKeep functions `<= 20` SLOC, McCabe `<= 8`, files `<= 300` SLOC, and tests `<= 0.100s` with `pytest.mark.parametrize` and `--blocked-report` exemptions documented in [python.md](../references/python.md) before editing code.  \n'
	_WT = Path(__file__).resolve().parents[2]
	_WARM = (AspectCatalog.build_registry(), (lambda reg: tuple((reg.load_check(s) for s in reg.all_specs())))(AspectCatalog.sub_registry(AspectCatalog.GIT_STAGED_ASPECT_IDS)), hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(_WT, [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]), tuple((importlib.import_module(m) for m in ('Df.Harness.Gate.GateEnforcementPolicy', 'Df.Harness.Gate.RepoLinkGate', 'Df.Harness.Gate.XrefStagedGate', 'agent_tools.gates.rules_semantic_ratchet', 'agent_tools.links'))), importlib.import_module('agent_tools.links').validate_file(_WT / 'references/legacy-v1-compatibility.md', local_anchors=True, readable_links=True), StagedGates(_WT, [], use_index=False, policy=TurnAspectPolicy.empty()).verify())
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :meth:`T50.t10()`
	# @used-by :meth:`T50.t11()`
	# @used-by :meth:`T50.t12()`
	# @used-by :meth:`T50.t13()`
	# @used-by :meth:`T50.t3()`
	# @used-by :meth:`T50.t4()`
	# @used-by :meth:`T50.t5()`
	# @used-by :meth:`T50.t7()`
	# @used-by :meth:`T50.t8()`
	# @used-by :meth:`T50.t9()`
	@classmethod
	def _seed_repo(cls, base: Path) -> Path:
		repo = base / 'repo'
		for d in (repo / 'rules', repo / 'apps/magento/rules', repo / 'references/rules', repo / 'skills'):
			d.mkdir(parents=True, exist_ok=True)
		(repo / 'paths.json').write_text('{}\n', encoding='utf-8')
		(repo / 'runtime.json').write_text('{}\n', encoding='utf-8')
		(repo / 'apps/magento/app.json').write_text(json.dumps({'aspects': [], 'entrypoints': {}, 'id': 'magento', 'rules_dir': 'rules', 'schema_version': 1, 'skills_dir': 'skills'}), encoding='utf-8')
		(repo / 'references/style.md').write_text('# Style\nBase style guide.\n', encoding='utf-8', newline='\n')
		(repo / 'references/python.md').write_text('# Python\nBase python guide.\n', encoding='utf-8', newline='\n')
		(repo / 'rules/11-code.md').write_text(cls._BASE_RULE, encoding='utf-8', newline='\n')
		(repo / 'apps/magento/rules/20-magento.md').write_text('---\ntrigger: model_decision\ndescription: "Magento"\n---\n# Magento\n## MAGENTO-1\nKeep `magento-deploy` and `<= 6` core adaptations verified via `WinAdaptationCatalog` before mutating remote stores.  \n', encoding='utf-8', newline='\n')
		return repo
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		anc = RuleSemanticRatchet.extract_anchors(self._BASE_RULE)
		self.assertEqual({'CODE-1', 'CODE-4'}, anc['headings'])
		self.assertTrue({'pytest.mark.parametrize', '--blocked-report'}.issubset(anc['backticks']))
		self.assertTrue({'<= 20', '<= 8', '<= 300', '<= 0.100s'}.issubset(anc['thresholds']))
		self.assertTrue({'../references/style.md', '../references/python.md'}.issubset(anc['links']))
		added = self._BASE_RULE + 'Add extra `<= 4` params guidance for new Python functions.  \n'
		res = RuleSemanticRatchet(Path('rules/11-code.md'), self._BASE_RULE, added).evaluate()
		self.assertTrue(res['valid'])
		self.assertEqual('PRESERVED', res['classification'])
		self.assertFalse(RulesAuditChecker.is_blind_reference_line('Read [python.md](../references/python.md) before editing Python source code files.'))
		self.assertTrue(RulesAuditChecker.is_blind_reference_line('See [python.md](../references/python.md).'))
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		drop_tok = self._BASE_RULE.replace('`pytest.mark.parametrize` and `--blocked-report`', 'exemptions')
		r_tok = RuleSemanticRatchet(Path('rules/11-code.md'), self._BASE_RULE, drop_tok).evaluate()
		self.assertFalse(r_tok['valid'])
		self.assertIn('RULES-SEMANTIC-RATCHET', r_tok['message'])
		self.assertIn('pytest.mark.parametrize', r_tok['message'])
		drop_num = self._BASE_RULE.replace('`<= 0.100s`', 'fast')
		r_num = RuleSemanticRatchet(Path('rules/11-code.md'), self._BASE_RULE, drop_num).evaluate()
		self.assertFalse(r_num['valid'])
		self.assertIn('<= 0.100s', r_num['message'])
		drop_hd = self._BASE_RULE.replace('## CODE-4\n', '')
		self.assertFalse(RuleSemanticRatchet(Path('rules/11-code.md'), self._BASE_RULE, drop_hd).evaluate()['valid'])
		shrunk = self._BASE_RULE.replace('Keep tabs, Yoda comparisons, single return `r`, and zero blank lines across all source files; preserve existing comments and formatting outside the current edit boundary per [style-guide](../references/style.md).  ', 'Tabs, `r`, per [style-guide](../references/style.md).  ')
		r_sh = RuleSemanticRatchet(Path('rules/11-code.md'), self._BASE_RULE, shrunk).evaluate()
		self.assertFalse(r_sh['valid'])
		self.assertIn('CODE-1', r_sh['message'])
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve())
			spec = repo / 'references/rules/code-decomposition.md'
			spec.write_text('# Code Decomposition\nKeep tests `<= 0.100s` with `pytest.mark.parametrize` and `--blocked-report` exemptions documented in [python.md](../python.md).  \n', encoding='utf-8', newline='\n')
			extracted = self._BASE_RULE.replace('tests `<= 0.100s` with `pytest.mark.parametrize` and `--blocked-report` exemptions documented in [python.md](../references/python.md) before editing code.', 'test rules when editing Python per [code-decomposition.md](../references/rules/code-decomposition.md) and [python.md](../references/python.md).')
			ok = RuleSemanticRatchet(repo / 'rules/11-code.md', self._BASE_RULE, extracted, repo_root=repo).evaluate()
			self.assertTrue(ok['valid'], ok)
			self.assertEqual('RULE_EXTRACT', ok['classification'])
			blind = self._BASE_RULE.replace(', and tests `<= 0.100s` with `pytest.mark.parametrize` and `--blocked-report` exemptions documented in [python.md](../references/python.md) before editing code.', '.  \nSee [code-decomposition.md](../references/rules/code-decomposition.md) and [python.md](../references/python.md).')
			self.assertFalse(RuleSemanticRatchet(repo / 'rules/11-code.md', self._BASE_RULE, blind, repo_root=repo).evaluate()['valid'])
			spec.write_text('# Code Decomposition\nOnly `pytest.mark.parametrize` migrated here.  \n', encoding='utf-8', newline='\n')
			partial = RuleSemanticRatchet(repo / 'rules/11-code.md', self._BASE_RULE, extracted, repo_root=repo).evaluate()
			self.assertFalse(partial['valid'])
			self.assertIn('--blocked-report', partial['message'])
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# RATCHET-OK: arch-auditor F3 isolated rules_semantic_ratchet from RulesBudgetGate into dedicated PreToolRegistry gate
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve())
			r_path, a_path = (repo / 'rules/11-code.md', repo / 'apps/magento/rules/20-magento.md')
			bad_r = self._BASE_RULE.replace('`--blocked-report` ', '')
			bad_a = '---\ntrigger: model_decision\ndescription: "Magento"\n---\n# Magento\n## MAGENTO-1\nKeep `magento-deploy` verified.  \n'
			reg = PreToolRegistry()
			only = [g for g in PreToolRegistry.discover(tool_name='write_file') if 'agent_tools.gates.rules_semantic_ratchet' == g['module']]
			with patch.object(PreToolRegistry, 'discover', return_value=only):
				budget_only = TurnAspectPolicy(grants={'gate.rules_budget': frozenset({'rule_file'})}, policy_sha256='g-b1')
				with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=budget_only):
					self.assertIn('RULES-SEMANTIC-RATCHET', str(reg.run('write_file', {'Content': bad_r, 'Path': str(r_path)}, {'cwd': str(repo)}, record_stall=False).get('reason') or ''))
					self.assertIn('RULES-SEMANTIC-RATCHET', str(reg.run('write_file', {'Content': bad_a, 'Path': str(a_path)}, {'cwd': str(repo)}, record_stall=False).get('reason') or ''))
				grant = TurnAspectPolicy(grants={'gate.rules_semantic_ratchet': frozenset({'rule_file'})}, policy_sha256='g-r1')
				with patch.object(StageAdapter, 'resolve_policy_for_pre_tool', return_value=grant):
					self.assertEqual('allow', reg.run('write_file', {'Content': bad_r, 'Path': str(r_path)}, {'cwd': str(repo)}, record_stall=False)['decision'])
					self.assertEqual('allow', reg.run('write_file', {'Content': bad_a, 'Path': str(a_path)}, {'cwd': str(repo)}, record_stall=False)['decision'])
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# RATCHET-OK: arch-auditor F3 isolated staged rules_semantic_ratchet from gate.rules_audit inside StagedGates.verify
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve())
			bad_r = self._BASE_RULE.replace('`--blocked-report` ', '')
			(repo / 'rules/11-code.md').write_text(bad_r, encoding='utf-8', newline='\n')
			with patch.object(Enforcement, 'git_head_text', side_effect=lambda _r, rel: self._BASE_RULE if 'rules/11-code.md' == rel else None), patch('Df.Harness.Gate.StagedGates.verify_staged_arch_audit', return_value=[]):
				audit_only = TurnAspectPolicy(grants={'gate.rules_audit': frozenset({'any'})}, policy_sha256='g-a1')
				errs = StagedGates(repo, ['rules/11-code.md'], use_index=False, policy=audit_only).verify()
				self.assertTrue(any(('RULES-SEMANTIC-RATCHET' in e for e in errs)), errs)
				grant = TurnAspectPolicy(grants={'gate.rules_semantic_ratchet': frozenset({'rule_file'})}, policy_sha256='g-s1')
				self.assertEqual([], StagedGates(repo, ['rules/11-code.md'], use_index=False, policy=grant).verify())
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		reg = AspectCatalog.build_registry()
		spec = reg.get('gate.rules_semantic_ratchet')
		self.assertIsNotNone(spec)
		self.assertEqual(('SCOPE-4', Polarity.DEFAULT_ENFORCED, True), (spec.rule_ref, spec.polarity, spec.waivable))
		self.assertEqual(('gate.rules_semantic_ratchet',), HarnessGateSpecs.aspect_ids_for_pre_tool('rules_semantic_ratchet'))
		self.assertEqual(('gate.rules_semantic_ratchet',), HarnessGateSpecs.aspect_ids_for_staged('rules_semantic_ratchet'))
		self.assertFalse(GateEnforcementPolicy.can_defer_pre_tool_module('rules_semantic_ratchet'))
		rel = 'scripts/Df/Harness/Gate/RuleSemanticRatchet.py'
		self.assertEqual([], NlParserBanSpecification.evaluate_source((self._WT / rel).read_text(encoding='utf-8'), rel_path=rel))
		roots = [r for p in hook_budget_ops.HOOK_TRANSITIVE_POLICIES.values() for r in p['roots']]
		self.assertEqual([], hook_budget_ops.dfh_evaluate_hot_hook_transitive_budgets(self._WT, roots))
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve())
			bad_r = self._BASE_RULE.replace('`--blocked-report` ', '')
			(repo / 'references/rules/code-decomposition.md').write_text('# Spec\nRestored `--blocked-report` policy.  \n', encoding='utf-8', newline='\n')
			(repo / 'rules/11-code.md').write_text(bad_r + 'Read [code-decomposition.md](../references/rules/code-decomposition.md) before editing Python source code files.  \n', encoding='utf-8', newline='\n')
			with patch.object(Enforcement, 'git_head_text', side_effect=lambda _r, rel: self._BASE_RULE if 'rules/11-code.md' == rel else None), patch('Df.Harness.Gate.StagedGates.verify_staged_arch_audit', return_value=[]):
				self.assertEqual([], StagedGates(repo, ['rules/11-code.md', 'references/rules/code-decomposition.md'], use_index=False, policy=TurnAspectPolicy.empty()).verify())
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve())
			bad_r = self._BASE_RULE.replace('`--blocked-report` ', '')
			(repo / 'references/rules/code-decomposition.md').write_text('# Spec\nRestored `--blocked-report` policy.  \n', encoding='utf-8', newline='\n')
			(repo / 'rules/11-code.md').write_text(bad_r + 'Read [code-decomposition.md](../references/rules/code-decomposition.md) before editing Python source code files.  \n', encoding='utf-8', newline='\n')
			with patch.object(Enforcement, 'git_head_text', side_effect=lambda _r, rel: self._BASE_RULE if 'rules/11-code.md' == rel else None):
				self.assertEqual([], RulesAuditor.verify_staged_semantic_ratchet(repo, ['rules/11-code.md', 'references/rules/code-decomposition.md'], use_index=False))
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t9(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve())
			(repo / 'references/style.md').write_text('# Style\nBase style guide.\nx\n', encoding='utf-8', newline='\n')
			(repo / 'references/python.md').write_text('# Python\n' + ('Long migrated python guide text. ' * 15) + '\n', encoding='utf-8', newline='\n')
			gutted = self._BASE_RULE.replace('Keep tabs, Yoda comparisons, single return `r`, and zero blank lines across all source files; preserve existing comments and formatting outside the current edit boundary per [style-guide](../references/style.md).  ', 'Tabs, `r`, per [style-guide](../references/style.md).  ')
			res = RuleSemanticRatchet(repo / 'rules/11-code.md', self._BASE_RULE, gutted, repo_root=repo).evaluate()
			self.assertFalse(res['valid'])
			self.assertIn('CODE-1', res['shrunk_sections'])
			base = '---\ntrigger: always_on\n---\n# Scope\n## SCOPE-4\nRead [arch](../skills/arch/SKILL.md) and keep `if` explicit.  \n'
			(repo / 'references/rules/scope.md').write_text('# Scope\nRead [upwork](../skills/upwork/SKILL.md) and keep modified rules explicit.  \n', encoding='utf-8', newline='\n')
			cand = '---\ntrigger: always_on\n---\n# Scope\n## SCOPE-4\nRead [scope](../references/rules/scope.md) before editing scope rules.  \n'
			r_col = RuleSemanticRatchet(repo / 'rules/00-scope.md', base, cand, repo_root=repo).evaluate()
			self.assertFalse(r_col['valid'])
			self.assertIn('../skills/arch/SKILL.md', r_col['missing'])
			self.assertIn('if', r_col['missing'])
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t10(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve())
			(repo / 'apps/magento/skills/deploy').mkdir(parents=True, exist_ok=True)
			(repo / 'apps/magento/skills/deploy/SKILL.md').write_text('# Deploy\nKeep `<= 6` core adaptations verified via `WinAdaptationCatalog` before mutating remote Magento stores.  \n', encoding='utf-8', newline='\n')
			app_old = (repo / 'apps/magento/rules/20-magento.md').read_text(encoding='utf-8')
			app_new = '---\ntrigger: model_decision\ndescription: "Magento"\n---\n# Magento\n## MAGENTO-1\nKeep `magento-deploy` verified via [deploy](../skills/deploy/SKILL.md) before mutating remote stores.  \n'
			r_app = RuleSemanticRatchet(repo / 'apps/magento/rules/20-magento.md', app_old, app_new, repo_root=repo).evaluate()
			self.assertTrue(r_app['valid'], r_app)
			self.assertEqual('RULE_EXTRACT', r_app['classification'])
			(repo / '.git').mkdir()
			draft = repo / 'rules/19-draft.md'
			draft.write_text(self._BASE_RULE, encoding='utf-8', newline='\n')
			with patch.object(Enforcement, 'git_head_text', return_value=None):
				self.assertIsNone(RuleSemanticRatchet.check_pre_tool('write_file', {'Content': self._BASE_RULE.replace('`--blocked-report` ', ''), 'Path': str(draft)}, {'cwd': str(repo)}))
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t11(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve())
			(repo / '.git').mkdir()
			(repo / 'rules/11-code.md').unlink()
			with patch.object(Enforcement, 'prewarm_staged') as m_pw, patch.object(Enforcement, 'git_head_text', side_effect=lambda _r, rel: self._BASE_RULE if 'rules/11-code.md' == rel else None):
				del_errs = RulesAuditor.verify_staged_semantic_ratchet(repo, ['rules/11-code.md'], use_index=False)
				self.assertTrue(any(('RULES-SEMANTIC-RATCHET' in e for e in del_errs)), del_errs)
				self.assertTrue(m_pw.called)
			(repo / 'references/rules/code-decomposition.md').write_text('# Spec\nRestored `--blocked-report` policy details for Python editing.  \n', encoding='utf-8', newline='\n')
			(repo / 'rules/11-code.md').write_text(self._BASE_RULE.replace('`--blocked-report` ', '') + 'Read [code-decomposition.md](../references/rules/code-decomposition.md) before editing Python source code files.  \n', encoding='utf-8', newline='\n')
			calls: list[list[str]] = []
			with patch.object(Enforcement, 'prewarm_staged', side_effect=lambda _r, rels, use_index=True: calls.append(list(rels))), patch.object(Enforcement, 'git_head_text', side_effect=lambda _r, rel: self._BASE_RULE if 'rules/11-code.md' == rel else None):
				self.assertEqual([], RulesAuditor.verify_staged_semantic_ratchet(repo, ['rules/11-code.md', 'references/rules/code-decomposition.md'], use_index=False))
			self.assertTrue(any(('references/rules/code-decomposition.md' in batch for batch in calls)), calls)
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t12(self) -> None:
		from agent_tools.gates import rules_semantic_ratchet as rsr_gate
		with patch.object(RuleSemanticRatchet, 'check_pre_tool') as m_chk:
			self.assertIsNone(rsr_gate.check('write_file', {'Path': 'C:/work/proj/scripts/foo.py', 'Content': 'x=1\n'}, {}))
			self.assertFalse(m_chk.called)
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve())
			frag_base = '---\ntrigger: model_decision\n---\n# Code\n## CODE-1\nBase style.\n## CODE-3\nKeep [CODE-1](#code-1) active across files and explain every required `issue_url` comment placement in detail before editing.  \n'
			(repo / 'references/rules/comments.md').write_text('# Comments\nKeep [CODE-1](../../rules/11-code.md#code-1) active across files and explain every required `issue_url` comment placement in detail.  \n', encoding='utf-8', newline='\n')
			frag_new = '---\ntrigger: model_decision\n---\n# Code\n## CODE-1\nBase style.\n## CODE-3\nFollow comment placement per [comments.md](../references/rules/comments.md) before modifying code.  \n'
			self.assertEqual((True, 'RULE_EXTRACT'), (lambda r: (r['valid'], r['classification']))(RuleSemanticRatchet(repo / 'rules/11-code.md', frag_base, frag_new, repo_root=repo).evaluate()))
			self.assertIn('RULES-SEMANTIC-RATCHET', str(rsr_gate.check('write_file', {'Path': 'rules/11-code.md', 'Content': self._BASE_RULE.replace('`--blocked-report` ', '')}, {'cwd': str(repo)}) or ''))
	# 2026-12-27 "Implement RuleSemanticRatchet against silent rule compression": https://github.com/dmitry-ai/harness/issues/1007
	# @used-by :mod:`unittest`
	def t13(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve())
			base = '---\ntrigger: always_on\n---\n# Doc\n## DOC-2\n' + ('Alpha rule clause text with detail. ' * 10) + 'Per [style](../references/style.md).  \n## DOC-3\n' + ('Beta rule clause text with detail. ' * 10) + 'Per [style](../references/style.md).  \n'
			cand = '---\ntrigger: always_on\n---\n# Doc\n## DOC-2\nShort alpha per [style](../references/style.md).  \n## DOC-3\nShort beta per [style](../references/style.md).  \n'
			(repo / 'references/style.md').write_text('# Style\nBase style guide.\n' + ('Migrated note. ' * 14) + '\n', encoding='utf-8', newline='\n')
			res = RuleSemanticRatchet(repo / 'rules/04-doc.md', base, cand, repo_root=repo).evaluate()
			self.assertFalse(res['valid'])
			self.assertEqual(['DOC-2', 'DOC-3'], res['shrunk_sections'])