# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Gate.RuleSemanticRatchet import RuleSemanticRatchet
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from agent_tools import links
import atexit
import importlib
import tempfile
import unittest
# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
class T60(unittest.TestCase):
	_TD = tempfile.TemporaryDirectory()
	_TD_REG = atexit.register(_TD.cleanup)
	_WARM = tuple((importlib.import_module(m) for m in ('Df.Harness.App.AppRegistry', 'Df.Harness.Gate.LegacyPowerShellGate', 'Df.Harness.Gate.RulesAuditChecker', 'Df.Harness.Gate.RulesBudgetPolicy', 'Df.Harness.Gate.RulesManifest', 'Df.Harness.Tdd.Enforcement')))
	_BASE_EXEC = '---\ntrigger: always_on\ndescription: "Execution"\n---\n# Execution\n## EXEC-1\nUse deterministic tools (`curl`/`urllib` prohibited) and fix local Harness defects in an isolated worktree with Red-First tests (`--blocked-report` is rejected) before finishing the task.  \n## EXEC-2\nKeep test methods `<= 20` SLOC and `<= 0.100s` with zero subprocesses.  \n'
	# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
	# @used-by :meth:`T60._seed_t2()`
	# @used-by :meth:`T60.t1()`
	# @used-by :meth:`T60.t3()`
	# @used-by tests/41–60/60.py
	@classmethod
	def _seed_repo(cls, name: str) -> Path:
		repo = Path(cls._TD.name).resolve() / name
		for sub in ('rules', 'references/rules', 'skills/demo'):
			(repo / sub).mkdir(parents=True, exist_ok=True)
		(repo / 'skills/demo/SKILL.md').write_text('---\nname: demo\ndescription: "Demo"\n---\n# Demo\n', encoding='utf-8', newline='\n')
		return repo
	# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
	# @used-by tests/41–60/60.py
	@classmethod
	def _seed_t2(cls) -> tuple[Path, Path, Path, Path]:
		ok_repo, bad_repo = (cls._seed_repo('t2_ok'), cls._seed_repo('t2_bad'))
		pad = f"{'Keep modules compact and single-purpose across codebases. ' * 105}  \n"
		valid_md = f'---\ntrigger: model_decision\ndescription: "Code"\n---\n# Code\n## CODE-4\nApply parameter limits defined in [code-decomp.md](../references/rules/code-decomp.md#parameter-limits) before editing source files.  \n{pad}'
		for repo, md_txt in ((ok_repo, valid_md), (bad_repo, valid_md.replace('#parameter-limits', '#missing-anchor'))):
			(repo / 'references/rules/code-decomp.md').write_text('# Code Decomposition\n## Parameter Limits\nKeep functions `<= 4` parameters.  \n', encoding='utf-8', newline='\n')
			(repo / 'rules/05-verify.md').write_text('---\ntrigger: always_on\ndescription: "Verify"\n---\n# Verify\n## VERIFY-2\nPrivate console unavailability never makes proven public facts `limited` or conditional `if`.  \n', encoding='utf-8', newline='\n')
			(repo / 'rules/11-code.md').write_text(md_txt, encoding='utf-8', newline='\n')
		enc_fp = ok_repo / 'references/rules/encoded-check.md'
		enc_fp.write_text('See [space](../rules/my%20rule.md).  \n', encoding='utf-8', newline='\n')
		return (ok_repo, bad_repo, ok_repo / 'rules/11-code.md', enc_fp)
	# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		repo = self._seed_repo('t1')
		rule_fp = repo / 'rules/08-exec.md'
		spec_fp = repo / 'references/rules/execution.md'
		compressed = '---\ntrigger: always_on\ndescription: "Execution"\n---\n# Execution\n## EXEC-1\nRepair local Harness defects via worktree.  \n## EXEC-2\nKeep test methods `<= 20` SLOC and `<= 0.100s` with zero subprocesses.  \n'
		res_blk = RuleSemanticRatchet(rule_fp, self._BASE_EXEC, compressed, repo_root=repo).evaluate()
		self.assertFalse(res_blk['valid'])
		self.assertEqual('BLOCKED', res_blk['classification'])
		self.assertIn('--blocked-report', res_blk['missing'])
		spec_fp.write_text('# Execution Spec\n## EXEC-1\nRaw shell HTTP (`curl`/`urllib`) is banned; fix local Harness defects in an isolated worktree with Red-First tests (`--blocked-report` is rejected) before finishing the task.  \n', encoding='utf-8', newline='\n')
		migrated = '---\ntrigger: always_on\ndescription: "Execution"\n---\n# Execution\n## EXEC-1\nFollow deterministic tool rules and self-repair invariants per [execution.md](../references/rules/execution.md#exec-1) when running shell tools.  \n## EXEC-2\nKeep test methods `<= 20` SLOC and `<= 0.100s` with zero subprocesses.  \n'
		rule_fp.write_text(migrated, encoding='utf-8', newline='\n')
		res_ok = RuleSemanticRatchet(rule_fp, self._BASE_EXEC, migrated, repo_root=repo).evaluate()
		self.assertTrue(res_ok['valid'], res_ok)
		self.assertEqual('RULE_EXTRACT', res_ok['classification'])
		audit = RulesAuditor(repo).audit()
		self.assertTrue(audit['valid'], audit['issues'])
	# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		ok_repo, bad_repo, md_rule, enc_fp = self._T2_FIXTURE
		self.assertGreater(md_rule.stat().st_size, 6000)
		self.assertTrue(RulesAuditor(ok_repo).audit()['valid'])
		self.assertEqual([], links.validate_file(md_rule, local_anchors=True, readable_links=True))
		codes = {i['code'] for i in RulesAuditor(bad_repo).audit()['issues']}
		self.assertIn('BROKEN_LINK', codes)
		self.assertTrue(links.validate_file(enc_fp, local_anchors=False, readable_links=True))
	# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		repo = self._seed_repo('t3')
		(repo / '.git').mkdir(exist_ok=True)
		spec_text = '# Arch Pivots\n## ARCH-2\nRun `arch-prepare-pivot` -> `arch-strategist` -> `arch-record-pivot` -> `--pivot-builder` on `STRATEGIC_PIVOT_REQUIRED`.  \n'
		(repo / 'references/rules/arch-pivots.md').write_text(spec_text, encoding='utf-8', newline='\n')
		base_rule = '---\ntrigger: always_on\ndescription: "Arch"\n---\n# Arch\n## ARCH-2\nOn `STRATEGIC_PIVOT_REQUIRED`, run the Clean-Slate CEGAR Pivot (`arch-strategist`).  \n'
		restored = '---\ntrigger: always_on\ndescription: "Arch"\n---\n# Arch\n## ARCH-2\nOn linked-worktree divergence (`STRATEGIC_PIVOT_REQUIRED`), run the Clean-Slate CEGAR Pivot (`arch-prepare-pivot` -> `arch-strategist` -> `arch-record-pivot` -> `--pivot-builder`) per [arch-pivots.md](../references/rules/arch-pivots.md#arch-2) when resolving divergence.  \n'
		shrunk = '---\ntrigger: always_on\ndescription: "Arch"\n---\n# Arch\n## ARCH-2\nRun pivot on divergence.  \n'
		staged = {'references/rules/arch-pivots.md': spec_text, 'rules/12-arch.md': restored}
		with patch('Df.Harness.Tdd.Enforcement.Enforcement.prewarm_staged'), patch('Df.Harness.Tdd.Enforcement.Enforcement.git_head_text', side_effect=lambda _r, rel: base_rule if 'rules/12-arch.md' == rel else None), patch('Df.Harness.Tdd.Enforcement.Enforcement.git_index_text', side_effect=lambda _r, rel: staged.get(rel)):
			self.assertEqual([], RulesAuditor.verify_staged_semantic_ratchet(repo, ['rules/12-arch.md']))
			staged['rules/12-arch.md'] = shrunk
			errs = RulesAuditor.verify_staged_semantic_ratchet(repo, ['rules/12-arch.md'])
		self.assertEqual(1, len(errs))
		self.assertIn('RULES-SEMANTIC-RATCHET', errs[0])
		self.assertIn('STRATEGIC_PIVOT_REQUIRED', errs[0])
_WARM_REPO = T60._seed_repo('_warm')
(_WARM_REPO / 'references/rules/warm.md').write_text('# Warm\n## W1\nOk.  \n', encoding='utf-8', newline='\n')
(_WARM_REPO / 'rules/00-warm.md').write_text('---\ntrigger: always_on\ndescription: "Warm"\n---\n# Warm\n## W1\nApply rules defined in [warm.md](../references/rules/warm.md#w1) before edits.  \n', encoding='utf-8', newline='\n')
T60._T2_FIXTURE = T60._seed_t2()
T60._WARM_AUDIT = (RulesAuditor(_WARM_REPO).audit(), links.validate_file(_WARM_REPO / 'rules/00-warm.md', local_anchors=True, readable_links=True))