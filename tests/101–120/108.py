# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Research.MarkdownHeadingParser import MarkdownHeadingParser
from Df.Harness.lib.markdown import dfh_markdown_it_parser
import unittest
# 2026-12-27
# "Enforce html=False option in dfh_markdown_it_parser":
# https://github.com/dmitry-ai/harness/issues/1121
# @used-by :mod:`unittest`
class T108(unittest.TestCase):
	_WARM = (dfh_markdown_it_parser(html=True), MarkdownHeadingParser('# Warm\n').parse())
	# 2026-12-27
	# "Enforce html=False option in dfh_markdown_it_parser":
	# https://github.com/dmitry-ai/harness/issues/1121
	# @used-by :mod:`unittest`
	def t1(self) -> None:
		samples = ('<div>\nscripts/Rogue.py\n</div>\n', '<h2>Target Architecture</h2>\n', '# 1. Architecture Falsifier <img alt="Target Architecture">\n', 'See <a href="scripts/Rogue.py">diff</a> and <img src="scripts/Rogue.py">.\n')
		for md in (dfh_markdown_it_parser(html=False), dfh_markdown_it_parser(preserve_links=True, html=False)):
			self.assertFalse(md.options.get('html'))
			for src in samples:
				toks = md.parse(src)
				types = self._all_types(toks)
				self.assertTrue('html_block' not in types and 'html_inline' not in types, (src, types))
				joined = '\n'.join((t.content for t in toks if 'inline' == t.type))
				self.assertIn(src.strip().lstrip('# 1.').strip()[:10], joined)
	# 2026-12-27
	# "Enforce html=False option in dfh_markdown_it_parser":
	# https://github.com/dmitry-ai/harness/issues/1121
	# @used-by :mod:`unittest`
	def t2(self) -> None:
		src = '<div>\nblock\n</div>\n\nSee <a href="x">y</a> and <img src="z">.\n'
		for md in (dfh_markdown_it_parser(), dfh_markdown_it_parser(html=True)):
			self.assertTrue(md.options.get('html'))
			types = self._all_types(md.parse(src))
			self.assertTrue('html_block' in types and 'html_inline' in types, types)
	# 2026-12-27
	# "Enforce html=False option in dfh_markdown_it_parser":
	# https://github.com/dmitry-ai/harness/issues/1121
	# @used-by :mod:`unittest`
	def t3(self) -> None:
		doc = '<!--\n# Commented Out\n-->\n# Real Title\n\n## <span>Setup</span> Guide\n'
		headings, anchors, ambiguous, title = MarkdownHeadingParser(doc).parse()
		self.assertEqual(('Real Title', set()), (title, ambiguous))
		self.assertEqual(['Real Title', 'Setup Guide'], [h['text'] for h in headings])
		self.assertEqual({'real-title', 'setup-guide'}, anchors)
	# 2026-12-27
	# "Enforce html=False option in dfh_markdown_it_parser":
	# https://github.com/dmitry-ai/harness/issues/1121
	# @used-by :meth:`T108.t1()`
	# @used-by :meth:`T108.t2()`
	@staticmethod
	def _all_types(tokens: list) -> set[str]:
		out: set[str] = set()
		for tok in tokens:
			out.add(tok.type)
			out.update((ch.type for ch in (tok.children or ())))
		return out
if '__main__' == __name__:
	unittest.main()
