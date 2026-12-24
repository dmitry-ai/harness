# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.EvidenceBundleIngestor import EvidenceBundleIngestor
class Verify1LinkTitleCheck:
	ASPECT_ID = 'verify1.link_title'
	RULE_REF = 'VERIFY-1'
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__response_auditor_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		idx = ctx.evidence_index()
		out: list[Violation] = []
		for label, href in idx.authored_links:
			if idx.is_descriptive_title_label(label, href):
				nu = EvidenceBundleIngestor.norm_url(href)
				tk = EvidenceBundleIngestor.discourse_topic_key(nu)
				obs_title = idx.observed_titles.get(nu) or (idx.observed_topic_titles.get(tk) if tk else None)
				if obs_title and (not idx.titles_compatible(label, obs_title)):
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'VERIFY-1 / LINK-1: Link title "{label}" for {href} contradicts saved observation title "{obs_title}"'))
		return tuple(out)