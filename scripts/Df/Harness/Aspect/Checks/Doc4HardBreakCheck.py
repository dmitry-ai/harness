# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.lib.hook_runtime_ops import _ANCHOR_LINE_RE, _update_fence
import re
class Doc4HardBreakCheck:
	ASPECT_ID = 'doc4.hard_break'
	RULE_REF = 'DOC-4'
	__LIST_RE = re.compile(r'^(?:[-*+]|\d+\.)\s+')
	# @used-by :meth:`Doc4HardBreakCheck.evaluate()`
	@classmethod
	def __is_missing_break(cls, line: str, stripped: str, next_line: str) -> bool:
		next_s = next_line.strip()
		is_prose = bool(stripped) and (not stripped.startswith(('#', '|', '---', '===', '>'))) and (not _ANCHOR_LINE_RE.fullmatch(stripped))
		continues = bool(next_s) and (not next_s.startswith(('#', '```', '~~~', '---', '===', '>', '|'))) and (not cls.__LIST_RE.match(next_s))
		return is_prose and continues and (not (line.endswith('  ') or line.endswith('\\')))
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		text = ctx.raw_text()
		out: list[Violation] = []
		if text:
			lines = text.split('\n')
			in_fence, marker, in_fm = (False, '', False)
			for idx, line in enumerate(lines):
				stripped = line.strip()
				if in_fm or (0 == idx and '---' == stripped):
					in_fm = not (in_fm and '---' == stripped)
					continue
				in_fence, marker, toggled = _update_fence(stripped, in_fence, marker)
				if (not toggled) and (not in_fence) and idx + 1 < len(lines) and self.__is_missing_break(line, stripped, lines[idx + 1]):
					msg = f"DOC-4 Line {idx + 1}: run-on text without a CommonMark hard line break detected. The line continues to the next without a blank line or two trailing spaces ('  \\n').\nLine: {stripped[:70]}"
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, line=idx + 1, fingerprint=f'{self.ASPECT_ID}:{stripped[:70]}'))
		return tuple(out)
