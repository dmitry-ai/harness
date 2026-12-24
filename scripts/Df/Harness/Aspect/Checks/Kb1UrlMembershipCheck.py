# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.EvidenceBundleIngestor import EvidenceBundleIngestor
class Kb1UrlMembershipCheck:
	ASPECT_ID = 'kb1.url_membership'
	RULE_REF = 'KB-1'
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__response_auditor_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		idx = ctx.evidence_index()
		kb_idx = idx.kb_membership_index()
		out: list[Violation] = []
		if None is not kb_idx:
			kb_urls, kb_topics = kb_idx
			for u in dict.fromkeys(idx.authored_urls):
				nu = EvidenceBundleIngestor.norm_url(u)
				tk = EvidenceBundleIngestor.discourse_topic_key(nu)
				in_http = nu in idx.observed_http_urls or (bool(tk) and tk in idx.observed_http_topics)
				if (not in_http) and nu not in kb_urls and (not tk or tk not in kb_topics):
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'KB-1 / KB-3: External URL in response is missing from \ua616/KB modules/Analysis.json (record verified sources in \ua616/KB before answer-prepare): {u}'))
		return tuple(out)