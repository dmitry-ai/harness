# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from Df.Harness.Gate.RulesAuditChecker import RulesAuditChecker
from Df.Harness.Gate.RulesBudgetPolicy import RulesBudgetPolicy
from Df.Harness.Idea.IdeaModels import IdeaModels
from Df.Harness.lib import cli_registry_defs
from Df.Harness.lib.hook_markdown_ops import dfh_markdown_slop_issues
from Df.Harness.lib.native_ag_plan import dfh_frontmatter, dfh_skills
from agent_tools.links import validate_file
import unittest
# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
class T61(unittest.TestCase):
	_DOCS = ('skills/df--\ua668/SKILL.md', 'skills/df--\ua668/references/layout-v2.md', 'skills/df--\ua668/references/intellij-idea.md', 'skills/df--\ua668/references/profile-contract.md', 'skills/df--\ua668/references/profiles/magento.md', 'skills/df--\ua668/references/profiles/generic.md')
	_REPO = Path(__file__).resolve().parents[2]
	_TOKENS = ('idea-detect', 'idea-audit', 'idea-apply', '--rename-only', '--title-prefix', '--auto-title-prefix', '--jvm-check', '--strict-names', '\u26ef \U0001d40c', 'Plans', '\ua66e \u227a', '\ua66e \u227b', '\ua66eM \u227a', '\ua66eM \u227b', '\U0001f56e 1', 'ask_question', '<No SDK>', 'df.idea', 'df.m', 'Magento.iml', 'df.tips/t/2412', 'PhpDebugGeneral', 'PhpServers', 'BaseProfile', 'ProfileRegistry', 'Discourse', 'Shopify', 'apps/magento', 'V2LayoutAuditor')
	_WARM = (dfh_markdown_slop_issues('# H\n'), validate_file(_REPO / 'references/legacy-v1-compatibility.md', local_anchors=True, readable_links=True))
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :meth:`T61.t3()`
	# @used-by :meth:`T61.t8()`
	@classmethod
	def _doc_text(cls, rel: str) -> str:
		p = cls._REPO / rel
		if not p.is_file():
			raise AssertionError(f'Missing expected skill document: {rel}')
		return p.read_text(encoding='utf-8')
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :meth:`T61.t4()`
	@classmethod
	def _rule_entries(cls) -> list[dict]:
		entries: list[dict] = []
		for rp in sorted((cls._REPO / 'rules').glob('*.md')):
			raw = rp.read_bytes()
			meta = dfh_frontmatter(rp)
			entries.append({'bytes': len(raw), 'estimated_tokens': (len(raw) + 3) // 4, 'label': f'rules/{rp.name}', 'name': rp.name, 'trigger': str(meta.get('trigger') or 'always_on')})
		return entries
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		skills = dfh_skills(self._REPO)
		self.assertIn('df--\ua668', skills)
		path, meta = skills['df--\ua668']
		self.assertEqual(self._REPO / 'skills/df--\ua668/SKILL.md', path)
		self.assertEqual('df--\ua668', meta['name'])
		self.assertIn('/df--\ua668', meta['description'])
		for rel in self._DOCS:
			self.assertTrue((self._REPO / rel).is_file(), rel)
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		for rel in self._DOCS[:2]:
			self.assertEqual([], validate_file(self._REPO / rel, local_anchors=True, readable_links=True), rel)
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		ij_text = self._doc_text('skills/df--\ua668/references/intellij-idea.md')
		for pat in IdeaModels.EXCLUDE_PATTERNS:
			self.assertIn(pat, ij_text, f'Missing excludePattern in intellij-idea.md: {pat}')
		corpus = '\n'.join((self._doc_text(rel) for rel in self._DOCS))
		for token in self._TOKENS:
			self.assertIn(token, corpus, f'Missing canonical token: {token}')
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :mod:`unittest`
	def t4(self) -> None:
		scope_txt = (self._REPO / 'rules/00-scope.md').read_text(encoding='utf-8')
		self.assertIn('[df--\ua668](../skills/df--\ua668/SKILL.md)', scope_txt)
		for rel in ('platforms/antigravity.md', 'platforms/codex.md', 'platforms/opencode.md', 'scripts/README-agent-tools.md'):
			self.assertIn('/df--\ua668', (self._REPO / rel).read_text(encoding='utf-8'), rel)
		self.assertIn('$df--\ua668', (self._REPO / 'platforms/codex.md').read_text(encoding='utf-8'))
		readme_txt = (self._REPO / 'scripts/README-agent-tools.md').read_text(encoding='utf-8')
		for cmd in ('idea-detect', 'idea-audit', 'idea-apply'):
			self.assertIn(cmd, readme_txt)
		entries = self._rule_entries()
		pol = RulesBudgetPolicy()
		self.assertEqual([], RulesAuditChecker.check_budget_smells(entries, [], max_always_on_bytes=pol.max_always_on_bytes, max_always_on_tokens=pol.max_always_on_tokens))
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :mod:`unittest`
	def t5(self) -> None:
		cli_registry_defs.dfh_ensure_builtin_plugins('idea-detect')
		expected = {'idea-apply': ('--title-prefix', '--auto-title-prefix', '--rename-only', '--jvm-check'), 'idea-audit': ('--jvm-check', '--strict-names'), 'idea-detect': ('--profile', '--format')}
		for cmd, flags in expected.items():
			self.assertIn(cmd, cli_registry_defs.REGISTRY)
			arg_names = {a[0] for a in cli_registry_defs.REGISTRY[cmd]['specs']}
			for flag in flags:
				self.assertIn(flag, arg_names, f'{cmd} missing {flag}')
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :mod:`unittest`
	def t6(self) -> None:
		for rel in self._DOCS[2:4]:
			self.assertEqual([], validate_file(self._REPO / rel, local_anchors=True, readable_links=True), rel)
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :mod:`unittest`
	def t7(self) -> None:
		for rel in self._DOCS[4:]:
			self.assertEqual([], validate_file(self._REPO / rel, local_anchors=True, readable_links=True), rel)
	# 2026-12-27 "Document /df--Ꙩ skill and wire platform adapters": https://github.com/dmitry-ai/harness/issues/1029
	# @used-by :mod:`unittest`
	def t8(self) -> None:
		combined = '\n\n'.join((self._doc_text(rel) for rel in self._DOCS))
		self.assertEqual([], dfh_markdown_slop_issues(combined))
if '__main__' == __name__:
	unittest.main()