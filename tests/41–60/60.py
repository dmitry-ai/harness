# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from unittest.mock import patch
from Df.Harness.Gate.RuleSemanticRatchet import RuleSemanticRatchet
from Df.Harness.Gate.RulesAuditor import RulesAuditor
from agent_tools import links
import importlib
import tempfile
import unittest
# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
class T60(unittest.TestCase):
	_BASE_EXEC = '---\ntrigger: always_on\ndescription: "Execution"\n---\n# Execution\n## EXEC-1\nUse deterministic tools (`curl`/`urllib` prohibited) and fix local Harness defects in an isolated worktree with Red-First tests (`--blocked-report` is rejected) before finishing the task.  \n## EXEC-2\nKeep test methods `<= 20` SLOC and `<= 0.100s` with zero subprocesses.  \n'
	# 2026-12-29 "Hermetize tests/41–60/60.py with 4500-byte RULE_EXTRACT verification":
	# https://github.com/dmitry-ai/harness/issues/1203
	_WARM = (tuple((importlib.import_module(m) for m in ('Df.Harness.App.AppRegistry', 'Df.Harness.Gate.LegacyPowerShellGate', 'Df.Harness.Gate.RepoLinkGate', 'Df.Harness.Gate.RuleRatchetAnchorExtractor', 'Df.Harness.Gate.RulesAuditChecker', 'Df.Harness.Gate.RulesBudgetPolicy', 'Df.Harness.Gate.RulesManifest', 'Df.Harness.Research.LinkAuditor', 'Df.Harness.Research.MarkdownHeadingParser', 'Df.Harness.Tdd.Enforcement', 'markdown_it'))), links.validate_content('# Warm\n## W1\nOk.  \n', local_anchors=True, readable_links=True))
	# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
	# 2026-12-29 "Hermetize tests/41–60/60.py with 4500-byte RULE_EXTRACT verification":
	# https://github.com/dmitry-ai/harness/issues/1203
	# @used-by :meth:`T60._seed_t2()`
	# @used-by :meth:`T60._seed_t4()`
	# @used-by :meth:`T60.t1()`
	# @used-by :meth:`T60.t3()`
	@staticmethod
	def _seed_repo(root: Path, name: str) -> Path:
		repo = root / name
		for sub in ('rules', 'references/rules', 'skills/demo'):
			(repo / sub).mkdir(parents=True, exist_ok=True)
		(repo / 'skills/demo/SKILL.md').write_text('---\nname: demo\ndescription: "Demo"\n---\n# Demo\n', encoding='utf-8', newline='\n')
		return repo
	# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
	# 2026-12-29 "Hermetize tests/41–60/60.py with 4500-byte RULE_EXTRACT verification":
	# https://github.com/dmitry-ai/harness/issues/1203
	# @used-by :meth:`T60.t2()`
	@classmethod
	def _seed_t2(cls, root: Path) -> tuple[Path, Path, Path, str]:
		repo = cls._seed_repo(root, 't2')
		head = '---\ntrigger: model_decision\ndescription: "Code"\n---\n# Code\n## CODE-4\nApply parameter limits defined in [code-decomp.md](../references/rules/code-decomp.md#parameter-limits) before editing source files.  \n'
		(repo / 'references/rules/code-decomp.md').write_text('# Code Decomposition\n## Parameter Limits\nKeep functions `<= 4` parameters.  \n', encoding='utf-8', newline='\n')
		md_rule = repo / 'rules/11-code.md'
		md_rule.write_text(f"{head}```text\n{'a' * 5850}\n```\n", encoding='utf-8', newline='\n')
		enc_fp = repo / 'references/rules/encoded-check.md'
		enc_fp.write_text('See [space](../rules/my%20rule.md).  \n', encoding='utf-8', newline='\n')
		return (repo, md_rule, enc_fp, head.replace('#parameter-limits', '#missing-anchor'))
	# 2026-12-29 "Hermetize tests/41–60/60.py with 4500-byte RULE_EXTRACT verification":
	# https://github.com/dmitry-ai/harness/issues/1203
	# @used-by :meth:`T60.t4()`
	@classmethod
	def _seed_t4(cls, root: Path) -> tuple[Path, Path, str, str]:
		repo = cls._seed_repo(root, 't4')
		pad = 'Use deterministic Harness verification gates across worktrees. ' * 64
		spec = f'# Execution and TDD\n## EXEC-1\nRaw shell HTTP (`curl`/`urllib`) is banned; fix local defects (`--blocked-report` rejected). {pad}  \n## EXEC-5\nEnforce atomic scope via `Linter.lint_issue_scope` (`exec5.issue_atomic_scope`) and `worktree-land`.  \n'
		(repo / 'references/rules/execution-and-tdd.md').write_text(spec, encoding='utf-8', newline='\n')
		orig = f'---\ntrigger: always_on\ndescription: "Execution"\n---\n# Execution\n## EXEC-1\nRaw shell HTTP (`curl`/`urllib`) is banned; fix local defects (`--blocked-report` rejected). {pad}  \n## EXEC-3\nNever touch user browser tabs; open agent tabs in a dedicated window.  \n## EXEC-5\nEnforce atomic scope via `Linter.lint_issue_scope` (`exec5.issue_atomic_scope`) and `worktree-land`.  \n## EXEC-6\nRestrict authenticated external actions to explicit instructions.  \n'
		trimmed = '---\ntrigger: always_on\ndescription: "Execution"\n---\n# Execution\n## EXEC-1\nFollow deterministic tool rules per [execution-and-tdd.md](../references/rules/execution-and-tdd.md#exec-1) when running tools.  \n## EXEC-3\nNever touch user browser tabs; open agent tabs in a dedicated window.  \n## EXEC-5\nEnforce atomic scope per [execution-and-tdd.md](../references/rules/execution-and-tdd.md#exec-5) when filing issues.  \n## EXEC-6\nRestrict authenticated external actions to explicit instructions.  \n'
		rule_fp = repo / 'rules/08-execution-and-tools.md'
		rule_fp.write_text(trimmed, encoding='utf-8', newline='\n')
		return (repo, rule_fp, orig, trimmed)
	# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		# 2026-12-29 "Hermetize tests/41–60/60.py with 4500-byte RULE_EXTRACT verification":
		# https://github.com/dmitry-ai/harness/issues/1203
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve(), 't1')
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
		# 2026-12-29 "Hermetize tests/41–60/60.py with 4500-byte RULE_EXTRACT verification":
		# https://github.com/dmitry-ai/harness/issues/1203
		with tempfile.TemporaryDirectory() as td:
			ok_repo, md_rule, enc_fp, bad_md = self._seed_t2(Path(td).resolve())
			self.assertGreater(md_rule.stat().st_size, 6000)
			self.assertTrue(RulesAuditor(ok_repo).audit()['valid'])
			self.assertEqual([], links.validate_file(md_rule, local_anchors=True, readable_links=True))
			md_rule.write_text(bad_md, encoding='utf-8', newline='\n')
			bad_repo = ok_repo
			codes = {i['code'] for i in RulesAuditor(bad_repo).audit()['issues']}
			self.assertIn('BROKEN_LINK', codes)
			self.assertTrue(links.validate_file(enc_fp, local_anchors=False, readable_links=True))
	# 2026-12-27 "Add canonical references/rules specifications and restore December rule clauses": https://github.com/dmitry-ai/harness/issues/1028
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		# 2026-12-29 "Hermetize tests/41–60/60.py with 4500-byte RULE_EXTRACT verification":
		# https://github.com/dmitry-ai/harness/issues/1203
		with tempfile.TemporaryDirectory() as td:
			repo = self._seed_repo(Path(td).resolve(), 't3')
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
	# 2026-12-29 "Hermetize tests/41–60/60.py with 4500-byte RULE_EXTRACT verification":
	# https://github.com/dmitry-ai/harness/issues/1203
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		with tempfile.TemporaryDirectory() as td:
			repo, rule_fp, orig, trimmed = self._seed_t4(Path(td).resolve())
			self.assertGreater(len(orig.encode('utf-8')), 4400)
			self.assertLessEqual(len(orig.encode('utf-8')), 4500)
			self.assertLessEqual(rule_fp.stat().st_size, 3800)
			res = RuleSemanticRatchet(rule_fp, orig, trimmed, repo_root=repo).evaluate()
			self.assertTrue(res['valid'], res)
			self.assertEqual('RULE_EXTRACT', res['classification'])
			audit = RulesAuditor(repo).audit()
			self.assertTrue(audit['valid'], audit['issues'])
			self.assertEqual([], audit['issues'])