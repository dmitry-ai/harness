# 2026-12-23 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-23 "Implement Wave 1 DOC-4/LINK-6/VERIFY-1 atomic checks and AspectCatalog": https://github.com/dmitry-ai/harness/issues/854
from __future__ import annotations
from pathlib import Path
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor
from Df.Harness.lib.hook_markdown_ops import dfh_infer_project_root, dfh_is_request_journal_file, dfh_is_scratch_draft_file
import re
class Verify1LocalNumbersCheck:
	ASPECT_ID = 'verify1.local_numbers'
	RULE_REF = 'VERIFY-1'
	# @used-by :meth:`Verify1LocalNumbersCheck.evaluate()`
	@staticmethod
	def __should_skip(p_obj: Path, norm_p: str) -> bool:
		return dfh_is_request_journal_file(norm_p) or dfh_is_scratch_draft_file(norm_p) or '/source/' in norm_p or 'source.md' == p_obj.name.lower()
	# @used-by :meth:`test_wave1_aspect_checks.Wave1AspectChecksTests.test_03_link6_and_verify1_atomic_checks_honor_surface_and_scratch_exclusions()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		text, raw_path = (ctx.raw_text(), ctx.target.path)
		out: list[Violation] = []
		if text and raw_path:
			p_obj, norm_p = (Path(raw_path), raw_path.replace('\\', '/').lower())
			if not self.__should_skip(p_obj, norm_p):
				exp_root = ctx.extra.get('project_root')
				proj_root = Path(str(exp_root)).resolve() if exp_root else dfh_infer_project_root(p_obj)
				issues = LocalSourceAuditor(proj_root, text, doc_path=p_obj, dedupe=False).run()
				for msg in issues:
					fp = re.sub(r'\bline\s+\d+\b', 'line', msg, flags=re.I)
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=msg, fingerprint=f'{self.ASPECT_ID}:{fp}'))
		return tuple(out)
