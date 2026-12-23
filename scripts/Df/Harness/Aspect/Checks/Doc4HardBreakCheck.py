# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
import re
# 2026-12-23 "Route MarkdownSlopGate through GateEngine and shared DOC-4 scan context": https://github.com/dmitry-ai/harness/issues/858
class Doc4HardBreakCheck:
	ASPECT_ID = 'doc4.hard_break'
	RULE_REF = 'DOC-4'
	__LINE_RE = re.compile(r'^DOC-4\s+Line\s+(\d+):')
	# @used-by :meth:`test_markdown_slop_gate_engine.MarkdownSlopGateEngineTests.test_01_aspect_catalog_sub_registry_and_stage_context_memoized_doc4_scan()`
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		out: list[Violation] = []
		for msg in ctx.doc4_sentence_issues():
			if 'run-on text without a CommonMark hard line break' in msg:
				m = self.__LINE_RE.match(msg)
				ln = int(m.group(1)) if None is not m else None
				fp = f"{self.ASPECT_ID}:{self.__LINE_RE.sub('', msg).strip()}"
				out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, line=ln, fingerprint=fp))
		return tuple(out)
