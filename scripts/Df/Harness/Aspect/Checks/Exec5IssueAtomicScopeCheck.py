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
	# @used-by :meth:`Df.Harness.Issue.Linter.Linter.lint_issue_scope()`
	# @used-by tests/81–100/82.py::T82::t4
	def evaluate(self, ctx: StageContext) -> tuple[Violation, ...]:
		extra = ctx.extra
		# 2026-12-27 "Wire live CLI context into issue atomicity verification": https://github.com/dmitry-ai/harness/issues/1058
		body = str(extra['body']) if None is not extra.get('body') else ctx.raw_text()
		title = str(extra.get('title') or '')
		errs = AtomicIssueContractSpecification.validate_leaf_passport(body, extra)
		if title or body:
			is_epic = bool(extra.get('is_parent')) and AtomicIssueContractSpecification.is_decomposition_required_text(body)
			errs.extend(IssueAtomicityVerifier.check_violations(title, body, {**extra, 'is_parent': is_epic}))
		return tuple((Violation(aspect_id=self.ASPECT_ID, rule_ref=self.RULE_REF, message=f"{e['code']}: {e['message']}", fingerprint=e['code']) for e in errs))