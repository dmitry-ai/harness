# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Reject backticked URLs and commit SHAs in GitHub issue linter": https://github.com/dmitry-ai/harness/issues/887
from __future__ import annotations
from pathlib import Path
import sys
import unittest
ROOT = Path(__file__).resolve().parents[1]
SCRIPTS = ROOT / 'scripts'
if str(SCRIPTS) not in sys.path:
	sys.path.insert(0, str(SCRIPTS))
class IssueLinterBacktickedLinksTests(unittest.TestCase):
	# @used-by :mod:`unittest`
	def test_01_allows_clickable_links_commands_placeholders_and_fenced_blocks(self) -> None:
		from Df.Harness.Issue.Linter import Linter
		clean = (
			'## Summary\n'
			'Commit [64c99e48](https://github.com/dmitry-ai/harness/commit/64c99e48) ([#880](https://github.com/dmitry-ai/harness/issues/880)) and bare https://github.com/dmitry-ai/harness/issues/886 or Commit 64c99e48.\n'
			'Template `https://github.com/<owner>/<repo>/issues/<N>` and command `curl https://example.com` and markdown link [commit `64c99e48`](https://github.com/dmitry-ai/harness/commit/64c99e48) stay allowed.\n'
			'```json\n{"Issue": "https://github.com/dmitry-ai/harness/issues/887"}\n```\n'
			'```text\nCommit `64c99e48` (`https://github.com/dmitry-ai/harness/issues/880`)\n```\n'
		)
		self.assertEqual([], Linter().lint(clean, check_structure_policy=False))
	# @used-by :mod:`unittest`
	def test_02_rejects_backticked_urls_and_commit_shas_in_prose(self) -> None:
		from Df.Harness.Issue.Linter import Linter
		linter = Linter()
		codes_both = {e['code'] for e in linter.lint('Commit `64c99e48` (`https://github.com/dmitry-ai/harness/issues/880`) broke it.\n', check_structure_policy=False)}
		self.assertIn('BACKTICKED_URL', codes_both)
		self.assertIn('BACKTICKED_COMMIT_SHA', codes_both)
		codes_ru = {e['code'] for e in linter.lint('- Commit: `290cd2998b14aaaa9978742ab83041fb830ea321`\nКоммит `abcdef1` сломал тест.\n', check_structure_policy=False)}
		self.assertIn('BACKTICKED_COMMIT_SHA', codes_ru)
	# @used-by :mod:`unittest`
	def test_03_handles_nested_tilde_fences_markdown_links_and_case_variants(self) -> None:
		from Df.Harness.Issue.Linter import Linter
		linter = Linter()
		allowed = (
			'Clickable links: [`https://github.com/dmitry-ai/harness/issues/887`](https://github.com/dmitry-ai/harness/issues/887), [commit `64c99e48` (fix)](https://github.com/dmitry-ai/harness/commit/64c99e48), and [commit `64c99e48`][c1].\n'
			'Ellipsis `https://...` stays allowed.\n'
			'````md\n```text\nCommit `64c99e48` (`https://example.com`)\n```\n````\n'
			'~~~text\nCommit `64c99e48` (`https://example.com`)\n~~~\n'
		)
		self.assertEqual([], linter.lint(allowed, check_structure_policy=False))
		codes_between = {e['code'] for e in linter.lint('Inline `` ``` `` mention, then **Commit:** `64c99e48` and `HTTPS://Example.com/x`, then `` ``` ``.\n', check_structure_policy=False)}
		self.assertIn('BACKTICKED_URL', codes_between)
		self.assertIn('BACKTICKED_COMMIT_SHA', codes_between)
		for sample in ('See commit SHA `abcdef1`.\n', 'Commits `64c99e48` and `abcdef1`.\n'):
			self.assertIn('BACKTICKED_COMMIT_SHA', {e['code'] for e in linter.lint(sample, check_structure_policy=False)}, sample)
if '__main__' == __name__:
	unittest.main()