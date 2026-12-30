# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
# 2026-12-30
# "Key cross-revision review finding tracking by requests and operation":
# https://github.com/dmitry-ai/harness/issues/1313
import json
from pathlib import Path
from Df.Core.lib.sha256 import df_sha256
from Df.Harness.Review.ApprovalChecker import ApprovalChecker
from Df.Harness.Review.ApprovedDigestCollector import ApprovedDigestCollector
from Df.Harness.Review.AuthorizedGroupSelector import AuthorizedGroupSelector
from Df.Harness.Review.FindingsClosureChecker import FindingsClosureChecker
from Df.Harness.Review.QuorumChecker import QuorumChecker
from Df.Harness.Review.SignificantFindingScanner import SignificantFindingScanner
from Df.Harness.Review.UnhandledVerdictChecker import UnhandledVerdictChecker
# 2026-12-30
# "Key cross-revision review finding tracking by requests and operation":
# https://github.com/dmitry-ai/harness/issues/1313
from agent_tools.research import inside
_REVIEW_SCHEMA = 2
# 2026-11-26 "Move analysis workflow classes into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/380
class QuorumEvaluator:
	# @used-by :func:`agent_tools.review._approved_digests()`
	# @used-by :func:`agent_tools.review.approval_current()`
	# @used-by :func:`agent_tools.review.findings_closed()`
	# @used-by :func:`agent_tools.review.has_unhandled_verdicts()`
	# @used-by :func:`agent_tools.review.latest_for_subject()`
	# @used-by :func:`agent_tools.review.quorum_satisfied()`
	# @used-by :func:`agent_tools.review.significant_findings()`
	# @used-by :meth:`Df.Harness.Review.Classifier.Classifier.classify()`
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__build_data()`
	# @used-by :meth:`Df.Harness.Review.PackageReader.PackageReader.__validate_current()`
	# @used-by :meth:`Df.Harness.Review.ReviewAuthorizer.ReviewAuthorizer.authorize()`
	# @used-by :meth:`Df.Harness.Text.ReviewAuthorizer.ReviewAuthorizer.authorize()`
	# @used-by :meth:`Df.Harness.Text.ReviewPackageReader.ReviewPackageReader.read()`
	# @used-by :meth:`Df.Harness.Text.ReviewPreparer.ReviewPreparer.__build_payload()`
	# @used-by :meth:`Df.Harness.Workflow.StageStatusEvaluator.StageStatusEvaluator.__stage_current()`
	# @used-by tests/141–160/160.py::T160::t2
	# @used-by tests/141–160/160.py::T160::t4
	# @used-by tests/141–160/160.py::T160::t5
	def __init__(self, root, state: dict, *, analysis_fn=None, package_reader=None, inside_fn=None) -> None:
		self.root = Path(root).resolve()
		self.state = state
		self.__analysis_fn = analysis_fn
		self.__package_reader = package_reader
		self.__inside_fn = inside_fn
	# @used-by :func:`agent_tools.review.approval_current()`
	# @used-by :meth:`Df.Harness.Workflow.StageStatusEvaluator.StageStatusEvaluator.__stage_current()`
	def approval_current(self, approval, *, package_reader=None) -> bool:
		reader = self.__package_reader if None is package_reader else package_reader
		return ApprovalChecker(self.root, self.state, self, approval, package_reader=reader, inside_fn=self.__inside_fn).check()
	# @used-by :func:`agent_tools.review._approved_digests()`
	# @used-by :meth:`Df.Harness.Review.Classifier.Classifier.classify()`
	def approved_claim_digests(self, *, exclude_package=None) -> set:
		return ApprovedDigestCollector(self.root, self.state, self, exclude_package=exclude_package, analysis_fn=self.__analysis_fn).digests()
	# @used-by :meth:`Df.Harness.Review.ReviewAuthorizer.ReviewAuthorizer.__validate_entry()`
	# @used-by :meth:`Df.Harness.Text.ReviewAuthorizer.ReviewAuthorizer.__check_entry()`
	def entry_proof_current(self, entry: dict) -> bool:
		from Df.Harness.Workflow.ReceiptVerifier import ReceiptVerifier
		return ReceiptVerifier(self.root, {'inputs': entry.get('proof', {})}).is_current()
	# @used-by :func:`agent_tools.review.findings_closed()`
	# @used-by :meth:`Df.Harness.Review.ReviewAuthorizer.ReviewAuthorizer.__validate_entry()`
	# @used-by :meth:`Df.Harness.Text.ReviewAuthorizer.ReviewAuthorizer.__check_entry()`
	def findings_closed(self, entry: dict) -> bool:
		return FindingsClosureChecker(self.root, self, entry).closed()
	# @used-by :func:`agent_tools.review.has_unhandled_verdicts()`
	# @used-by tests/141–160/160.py::T160::t2
	# @used-by tests/141–160/160.py::T160::t5
	def has_unhandled_verdicts(self, package: dict, latest=None) -> bool:
		return UnhandledVerdictChecker(self.state, self, package, latest).has_unhandled()
	# @used-by :func:`agent_tools.review.latest_for_subject()`
	def latest_for_subject(self, package: dict) -> dict:
		r: dict = {}
		for entry in self.state['reviews']:
			# 2026-12-30
			# "Key cross-revision review finding tracking by requests and operation":
			# https://github.com/dmitry-ai/harness/issues/1313
			if _REVIEW_SCHEMA == entry.get('schema_version') and QuorumEvaluator.matches_scope(entry, package, root=self.root):
				r[entry['reviewer_id']] = entry
		return r
	# @used-by :func:`agent_tools.review.quorum_satisfied()`
	def quorum_satisfied(self, package: dict, latest: dict, eligible: list[dict], *, allow_falsifier_or_cached: bool=True) -> bool:
		return QuorumChecker(self, package, latest, eligible, allow_falsifier_or_cached=allow_falsifier_or_cached).satisfied()
	# @used-by :meth:`Df.Harness.Review.ReviewAuthorizer.ReviewAuthorizer.authorize()`
	# @used-by :meth:`Df.Harness.Text.ReviewAuthorizer.ReviewAuthorizer.authorize()`
	# @used-by tests/141–160/160.py::T160::t2
	def select_authorized_group(self, groups: dict, *, allow_routine_self: bool=True, allow_falsifier_or_cached: bool=True):
		return AuthorizedGroupSelector(self, groups, allow_routine_self=allow_routine_self, allow_falsifier_or_cached=allow_falsifier_or_cached).select()
	# @used-by :func:`agent_tools.review.significant_findings()`
	# @used-by :meth:`Df.Harness.Review.PackagePreparer.PackagePreparer.__build_data()`
	# @used-by :meth:`Df.Harness.Review.PackageReader.PackageReader.__validate_current()`
	# @used-by :meth:`Df.Harness.Text.ReviewPackageReader.ReviewPackageReader.read()`
	# @used-by :meth:`Df.Harness.Text.ReviewPreparer.ReviewPreparer.__build_payload()`
	# @used-by tests/141–160/160.py::T160::t4
	# @used-by tests/141–160/160.py::T160::t5
	def significant_findings(self, subject: str | dict) -> bool:
		return SignificantFindingScanner(self.root, self.state, self, subject).has_significant()
	# 2026-12-30
	# "Key cross-revision review finding tracking by requests and operation":
	# https://github.com/dmitry-ai/harness/issues/1313
	# @used-by :meth:`QuorumEvaluator.matches_scope()`
	@staticmethod
	def __hydrate_entry_scope(entry: dict, root: Path | None) -> dict:
		r = entry
		if None is not root and isinstance(entry.get('package'), str) and entry['package'] and ((not entry.get('requests')) or ('operation' not in entry)):
			try:
				pkg_p = inside(root, entry['package'])
				raw = pkg_p.read_bytes() if pkg_p.is_file() else b''
				exp_sha = entry.get('package_sha256')
				if raw and ((not exp_sha) or df_sha256(raw) == exp_sha):
					pkg = json.loads(raw.decode('utf-8'))
					if isinstance(pkg, dict):
						r = {**entry, 'operation': entry.get('operation') or pkg.get('operation'), 'requests': entry.get('requests') or pkg.get('requests')}
			except (OSError, ValueError):
				r = entry
		return r
	# 2026-12-30
	# "Key cross-revision review finding tracking by requests and operation":
	# https://github.com/dmitry-ai/harness/issues/1313
	# @used-by :meth:`Df.Harness.Review.AddressedReviewResolver.AddressedReviewResolver.__resolve_one()`
	# @used-by :meth:`QuorumEvaluator.latest_for_subject()`
	# @used-by tests/141–160/160.py::T160::t1
	# @used-by tests/141–160/160.py::T160::t5
	@staticmethod
	def matches_scope(entry: dict, target: str | dict, *, root: Path | None=None) -> bool:
		if isinstance(target, str):
			r = entry.get('subject_sha256') == target
		elif bool(target.get('subject_sha256')) and entry.get('subject_sha256') == target.get('subject_sha256'):
			r = True
		else:
			eff = QuorumEvaluator.__hydrate_entry_scope(entry, root)
			ek, tk = (QuorumEvaluator.scope_key(eff), QuorumEvaluator.scope_key(target))
			r = 'scope' == ek[0] and ek == tk
		return r
	# 2026-12-30
	# "Key cross-revision review finding tracking by requests and operation":
	# https://github.com/dmitry-ai/harness/issues/1313
	# @used-by :meth:`QuorumEvaluator.matches_scope()`
	# @used-by tests/141–160/160.py::T160::t1
	@staticmethod
	def scope_key(item: dict) -> tuple[str, str]:
		reqs = item.get('requests')
		if isinstance(reqs, (list, tuple)) and reqs:
			norm = [{'id': str(x.get('id') or ''), 'text': str(x.get('text') or '')} if isinstance(x, dict) else str(x) for x in reqs]
			r = ('scope', json.dumps({'operation': str(item.get('operation') or ''), 'requests': norm}, ensure_ascii=False, sort_keys=True))
		else:
			r = ('subject', str(item.get('subject_sha256') or ''))
		return r
