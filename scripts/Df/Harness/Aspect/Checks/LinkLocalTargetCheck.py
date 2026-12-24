# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
from __future__ import annotations
from pathlib import Path
from typing import Any
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.LocalSourceAuditor import LocalSourceAuditor
from Df.Harness.Grounding.MarkdownBaselineResolver import MarkdownBaselineResolver
from Df.Harness.Grounding.MarkdownRatchet import MarkdownRatchet
from Df.Harness.lib.grounding import dfh_is_normative_harness_doc
import re
class LinkLocalTargetCheck:
	ASPECT_ID = 'link.local_target'
	RULE_REF = 'LINK-1'
	# @used-by :meth:`LinkLocalTargetCheck.__check_touched_markdown()`
	@staticmethod
	def __audit_touched_text(idx: Any, tf_path: Path, tf_text: str, grounding_cache: dict) -> list[str]:
		baseline = MarkdownBaselineResolver(tf_path, turn=idx.turn, turn_state=idx.turn_state).resolve()
		obs_texts = idx.grounding_observed_texts()
		if None is baseline:
			r = LocalSourceAuditor(idx.root, tf_text, doc_path=tf_path, observed_texts=obs_texts, cache=grounding_cache).run()
		else:
			before = LocalSourceAuditor(idx.root, baseline, doc_path=tf_path, observed_texts=obs_texts, cache=grounding_cache, dedupe=False).run()
			after = LocalSourceAuditor(idx.root, tf_text, doc_path=tf_path, observed_texts=obs_texts, cache=grounding_cache, dedupe=False).run()
			r = MarkdownRatchet.new_grounding_issues(before, after)
		return r
	# @used-by :meth:`LinkLocalTargetCheck.evaluate()`
	@classmethod
	def __check_touched_markdown(cls, idx: Any, tf_str: str, grounding_cache: dict, out: list[str]) -> None:
		tf_norm = '/' + tf_str.replace('\\', '/').lower().lstrip('/')
		if tf_str and tf_norm.endswith('.md') and ('/req/' not in tf_norm) and ('/res/' not in tf_norm) and (not re.search('/\\ua66e/(?:[^/]+/)?[\\u227a\\u227b]/', tf_norm)) and ('/source/' not in tf_norm) and (not tf_norm.endswith('/source.md')) and (not dfh_is_normative_harness_doc(Path(tf_norm))):
			try:
				tf_path = Path(tf_str)
				tf_path = tf_path.resolve() if tf_path.is_absolute() else (idx.root / tf_path).resolve()
				if tf_path.is_file():
					tf_text = tf_path.read_text(encoding='utf-8', errors='replace')
					for iss in cls.__audit_touched_text(idx, tf_path, tf_text, grounding_cache):
						msg = f'{tf_path.name} ({tf_path.parent.parent.name}): {iss}'
						if msg not in out:
							out.append(msg)
			except OSError:
				pass
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__response_auditor_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		idx = ctx.evidence_index()
		out: list[str] = []
		if None is not idx.root:
			grounding_cache: dict = {}
			for iss in LocalSourceAuditor(idx.root, idx.response, observed_texts=idx.grounding_observed_texts(), cache=grounding_cache).run():
				if iss not in out:
					out.append(iss)
			for tf in idx.touched_files or []:
				self.__check_touched_markdown(idx, str(tf).strip(), grounding_cache, out)
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in out))