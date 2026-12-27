# 2026-12-27 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Aspect.StageContext import StageContext
from Df.Harness.Aspect.Violation import Violation
from Df.Harness.Issue.AtomicIssueContractSpecification import AtomicIssueContractSpecification
from Df.Harness.Issue.IssueAtomicityVerifier import IssueAtomicityVerifier
# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
class Exec5IssueAtomicScopeCheck:
	ASPECT_ID = 'exec5.issue_atomic_scope'
	RULE_REF = 'EXEC-5'
	# 2026-12-27 "Implement IssueAtomicityVerifier and register exec5.issue_atomic_scope in AspectCatalog": https://github.com/dmitry-ai/harness/issues/1051
	# @used-by :meth:`Df.Harness.Aspect.AspectCatalog.AspectCatalog.__issue_scope_specs()`
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		extra = ctx.extra
		body = str(extra['body']) if 'body' in extra and None is not extra['body'] else ctx.raw_text()
		title = str(extra.get('title') or '')
		errs = AtomicIssueContractSpecification.validate_leaf_passport(body, extra)
		if title or body:
			errs.extend(IssueAtomicityVerifier.check_violations(title, body, extra))
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"{e['code']}: {e['message']}", fingerprint=e['code']) for e in errs))