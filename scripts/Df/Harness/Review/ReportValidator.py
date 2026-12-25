# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Analysis.IssueHintAnnotator import IssueHintAnnotator
from Df.Harness.Review.ClaimReviewValidator import ClaimReviewValidator
from Df.Harness.Review.EnvelopeValidator import EnvelopeValidator
from Df.Harness.Review.FalsifierValidator import FalsifierValidator
from Df.Harness.Review.FindingValidator import FindingValidator
# 2026-12-08 "Extract zero-dependency leaf review contracts for Upwork and arch validators": https://github.com/dmitry-ai/harness/issues/637
from Df.Harness.Review.ReportContract import REVIEW_SCHEMA, SCOPES
from Df.Qa.lib.validation.check_strict import df_is_sne
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class ReportValidator:
	# @used-by :func:`Df.Harness.lib.text_review.dfh_text_review_issues()`
	# @used-by :func:`agent_tools.review.report_issues()`
	# @used-by :meth:`Df.Harness.Review.VerdictPreparer.VerdictPreparer.__load_and_check()`
	def __init__(self, package: dict, *, candidate=None, text_checks=(), source_reviewer=None, require_envelope: bool=False) -> None:
		from agent_tools.path_registry import canonicalize_root_dir
		self.candidate = candidate
		self.expected = {c['claim_id'] for c in package['claims']}
		self.package = package
		self.package_claims = {c['claim_id']: c for c in package['claims']}
		self.pkg_root = canonicalize_root_dir(package['project_root']) if df_is_sne(package.get('project_root')) else None
		self.require_envelope = require_envelope
		self.source_reviewer = source_reviewer
		self.targets = {c['claim_id']: c['essence'] for c in package['claims']}
		self.text_checks = tuple(text_checks)
	# @used-by :meth:`ReportValidator.validate()`
	def __check_text_checks(self, data: dict, issues: list[str]) -> None:
		if self.text_checks:
			for item in data.get('claim_reviews', []):
				if isinstance(item, dict):
					checks = item.get('text_checks')
					if not isinstance(checks, dict) or any((not df_is_sne(checks.get(key)) for key in self.text_checks)):
						issues.append(str(item.get('claim_id')) + ': assess source applicability, scope, role, relevance, deduplication and numerical provenance')
	# @used-by :meth:`Df.Harness.Review.VerdictRecorder.VerdictRecorder.record()`
	# @used-by :meth:`ReportValidator.validate()`
	@staticmethod
	def is_falsifier_report(data: dict) -> bool:
		return 'falsifier' == data.get('review_mode') or ('disproved_claims' in data and 'claim_reviews' not in data)
	# @used-by :func:`Df.Harness.lib.text_review.dfh_text_review_issues()`
	# @used-by :func:`agent_tools.review.report_issues()`
	# @used-by :meth:`Df.Harness.Review.VerdictPreparer.VerdictPreparer.__load_and_check()`
	def validate(self, data: dict) -> list[str]:
		r = EnvelopeValidator(data, self.package, review_schema=REVIEW_SCHEMA, scopes=SCOPES, require_envelope=self.require_envelope).issues()
		if self.is_falsifier_report(data):
			FalsifierValidator(self.package, self.expected, self.pkg_root).check(data, r)
		else:
			ClaimReviewValidator(self.package, self.expected, self.package_claims, self.targets, self.candidate).check(data, r)
		FindingValidator(self.package, self.expected).check(data, r)
		self.__check_text_checks(data, r)
		if None is not self.source_reviewer:
			try:
				self.source_reviewer(data, self.package)
			except (OSError, ValueError, KeyError, TypeError) as exc:
				r.append(str(exc))
		return IssueHintAnnotator('review', r).annotate()
