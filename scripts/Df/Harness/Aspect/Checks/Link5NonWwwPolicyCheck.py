# 2026-12-24 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-24 "Implement EvidenceIndexProvider and atomic ResponseAuditor aspect checks": https://github.com/dmitry-ai/harness/issues/875
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Research.UserUrlPolicy import UserUrlPolicy
class Link5NonWwwPolicyCheck:
	ASPECT_ID = 'link5.non_www_policy'
	RULE_REF = 'LINK-5'
	# 2026-12-24 "Switch ResponseAuditor onto GateEngine and EvidenceIndexProvider": https://github.com/dmitry-ai/harness/issues/876
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__response_auditor_specs()`
	# @uses :meth:`Df.Harness.Aspect.Providers.EvidenceIndexProvider.EvidenceIndexProvider.client_site_hosts()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		idx = ctx.evidence_index()
		if not idx.user_facing_urls:
			r: tuple[Violation, ...] = ()
		else:
			policy = UserUrlPolicy(working_apex_hosts=idx.working_apex_hosts, failed_apex_hosts=idx.failed_apex_hosts, client_site_hosts=idx.client_site_hosts())
			r = tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=m) for m in policy.check_urls(idx.user_facing_urls)))
		return r