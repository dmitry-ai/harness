# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.lib.hook_runtime_ops import MULTI_SENT_RE, _ANCHOR_LINE_RE, _clean_doc4_line, _update_fence
class Doc4SingleSentenceCheck:
	ASPECT_ID = 'doc4.single_sentence'
	RULE_REF = 'DOC-4'
	# @used-by :meth:`Doc4SingleSentenceCheck.evaluate()`
	@staticmethod
	def __is_prose_line(stripped: str) -> bool:
		return bool(stripped) and (not stripped.startswith(('#', '|', '---', '===', '>'))) and (not _ANCHOR_LINE_RE.fullmatch(stripped))
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_02_doc4_atomic_checks_evaluate_ratchet_and_respect_surface_waivers()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		text = ctx.raw_text()
		out: list[Violation] = []
		if text:
			in_fence, marker, in_fm = (False, '', False)
			for idx, line in enumerate(text.split('\n')):
				stripped = line.strip()
				if in_fm or (0 == idx and '---' == stripped):
					in_fm = not (in_fm and '---' == stripped)
					continue
				in_fence, marker, toggled = _update_fence(stripped, in_fence, marker)
				if (not toggled) and (not in_fence) and self.__is_prose_line(stripped) and MULTI_SENT_RE.search(_clean_doc4_line(line, ignore_case=True)):
					msg = f'DOC-4 Line {idx + 1}: multiple sentences detected on a single line (rule DOC-4). Every sentence must start on a new physical line.\nFragment: {stripped[:80]}'
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, line=idx + 1, fingerprint=f'{self.ASPECT_ID}:{stripped[:80]}'))
		return tuple(out)
