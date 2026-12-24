# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.EvidenceBundleIngestor import EvidenceBundleIngestor
from Df.Harness.lib.grounding import dfh_norm_quote_text, dfh_quote_segments_present
class Verify1QuoteMatchCheck:
	ASPECT_ID = 'verify1.quote_match'
	RULE_REF = 'VERIFY-1'
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__response_auditor_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		idx = ctx.evidence_index()
		out: list[Violation] = []
		for href, q_raw in idx.attributed_quotes:
			nu = EvidenceBundleIngestor.norm_url(href)
			texts = list(idx.observed_texts.get(nu) or ())
			if nu in idx.observed_error_probes and nu in idx.verified_probe_error_urls:
				texts.extend(idx.observed_error_probe_texts.get(nu) or ())
			if nu not in idx.client_urls and texts:
				obs_blob = ' '.join((dfh_norm_quote_text(t) for t in texts))
				if not dfh_quote_segments_present(q_raw, obs_blob, 15):
					preview = ' '.join(q_raw.split())[:80]
					out.append(Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f'VERIFY-1 / LINK-1: Verbatim quote \u00ab{preview}\u00bb attributed to {href} is absent from the saved observation in \ua616/KB/Evidence'))
		return tuple(out)