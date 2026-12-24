# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
from __future__ import annotations
from typing import Any
from urllib.parse import urlsplit
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Grounding.EvidenceBundleIngestor import EvidenceBundleIngestor
from Df.Harness.lib.grounding_md import dfh_external_anchor_issues
class Verify1EvidencePresenceCheck:
	ASPECT_ID = 'verify1.evidence_presence'
	RULE_REF = 'VERIFY-1'
	# @used-by :meth:`Verify1EvidencePresenceCheck.evaluate()`
	@classmethod
	def __check_link(cls, idx: Any, label: str, href: str, out: list[Violation]) -> None:
		host = (urlsplit(href).hostname or '').lower()
		nu = EvidenceBundleIngestor.norm_url(href)
		if host not in ('localhost', '127.0.0.1', '::1') and nu not in idx.client_urls:
			tk = EvidenceBundleIngestor.discourse_topic_key(nu)
			in_err = nu in idx.observed_error_probes and nu in idx.verified_probe_error_urls
			if nu not in idx.observed_urls and (not tk or tk not in idx.observed_topics) and (not in_err):
				reason = f' ({idx.invalid_observations[nu]})' if nu in idx.invalid_observations else ''
				qual = ' valid' if reason else ''
				loc = '\ua616/KB/Evidence' if reason else '\ua616/KB/Evidence/HTTP or \ua616/KB/Evidence'
				out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=f'VERIFY-1 / KB-3: External article link [{label}]({href}) has no{qual} saved observation in {loc}{reason}'))
			else:
				for msg in dfh_external_anchor_issues(label, href, nu, idx.observed_anchors, idx.response):
					out.append(Violation(aspect_id=cls.ASPECT_ID, rule_ref=cls.RULE_REF, message=msg))
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__response_auditor_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		idx = ctx.evidence_index()
		out: list[Violation] = []
		if None is not idx.root:
			for label, href in idx.authored_links:
				self.__check_link(idx, label, href, out)
		return tuple(out)