# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.lib.grounding_md import dfh_find_markdown_table_lines
import re
class Doc4MarkdownTableCheck:
	ASPECT_ID = 'doc4.markdown_table'
	RULE_REF = 'DOC-4'
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		text = ctx.raw_text()
		aid = 'doc4.markdown_table.rule_file' if 'rule_file' == ctx.target.surface else self.ASPECT_ID
		out: list[Violation] = []
		if text:
			lines = text.splitlines()
			for ln in dfh_find_markdown_table_lines(text):
				hdr = re.sub(r'\s+', ' ', lines[ln - 1].strip()) if 1 <= ln <= len(lines) else ''
				msg = f'DOC-4 Line {ln}: Markdown table detected; Markdown tables are forbidden by rule DOC-4 (rewrite as structured prose or a list).'
				out.append(Violation(aspect_id=aid, rule_ref=self.RULE_REF, message=msg, line=ln, fingerprint=f'{aid}:{hdr}'))
		return tuple(out)
