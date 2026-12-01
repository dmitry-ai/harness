# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Collection, Mapping
from typing import Any
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
class FindingScopeSpecification:
	__ROUND_KINDS = frozenset({'design', 'response'})
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __is_module_target(target: Any) -> bool:
		tok = str(target or '').strip()
		return '/' in tok or '\\' in tok or tok.endswith(('.py', '.js', '.ts', '.java', '.php', '.go', '.rs', '.json', '.md'))
	# @used-by :meth:`FindingScopeSpecification.applies_to_commit()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_response()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	@staticmethod
	def __is_owned_or_unknown(finding: Mapping[str, Any], conversation_id: str | None, owners: Mapping[str, Any]) -> bool:
		owner = FindingScopeSpecification.finding_owner(finding, owners)
		cid = FindingScopeSpecification.__norm(conversation_id)
		return (not cid) or (not owner) or cid == owner
	# @used-by :meth:`FindingScopeSpecification.applies_to_commit()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	@staticmethod
	def __is_response(finding: Mapping[str, Any]) -> bool:
		return 'response' == finding.get('subject_kind')
	# @used-by :meth:`FindingScopeSpecification.__is_owned_or_unknown()`
	# @used-by :meth:`FindingScopeSpecification.__same_round()`
	# @used-by :meth:`FindingScopeSpecification.finding_owner()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __norm(value: Any) -> str:
		return str(value or '').strip().lower()
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __same_repo_scope(finding: Mapping[str, Any], pkg: Mapping[str, Any]) -> bool:
		f_slug = RepoReceiptSpecification.issue_slug(finding.get('issue_url'))
		p_slug = RepoReceiptSpecification.issue_slug(pkg.get('issue_url'))
		if None is not f_slug or None is not p_slug:
			r = f_slug == p_slug
		elif None is not finding.get('target_repo') or None is not pkg.get('target_repo'):
			r = str(finding.get('target_repo') or '').casefold() == str(pkg.get('target_repo') or '').casefold()
		else:
			r = True
		return r
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_rejection()`
	@staticmethod
	def __same_round(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, owners: Mapping[str, Any]) -> bool:
		kind = pkg.get('subject_kind')
		owner = FindingScopeSpecification.finding_owner(finding, owners)
		f_issue = FindingScopeSpecification.__norm(finding.get('issue_url'))
		p_issue = FindingScopeSpecification.__norm(pkg.get('issue_url'))
		f_repo = str(finding.get('target_repo') or '').casefold()
		same_owner = bool(owner) and FindingScopeSpecification.__norm(parent_id) == owner
		same_scope = (f_issue == p_issue or ('response' == kind and (not f_issue))) and f_repo in ('', str(pkg.get('target_repo') or '').casefold())
		return kind in FindingScopeSpecification.__ROUND_KINDS and kind == finding.get('subject_kind') and same_owner and same_scope
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__commit_finding_messages()`
	@staticmethod
	def applies_to_commit(finding: Mapping[str, Any], conversation_id: str | None, staged_rels: Collection[str], owners: Mapping[str, Any]) -> bool:
		return (not FindingScopeSpecification.__is_response(finding)) and (finding.get('target') in staged_rels or FindingScopeSpecification.__is_owned_or_unknown(finding, conversation_id, owners))
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.blocking_findings()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	@staticmethod
	def applies_to_response(finding: Mapping[str, Any], conversation_id: str | None, owners: Mapping[str, Any]) -> bool:
		return FindingScopeSpecification.__is_owned_or_unknown(finding, conversation_id, owners)
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_against_index()`
	@staticmethod
	def applies_to_write(finding: Mapping[str, Any], conversation_id: str | None, rel: str, triggered: bool, owners: Mapping[str, Any]) -> bool:
		target = finding.get('target')
		return (not FindingScopeSpecification.__is_response(finding)) and (rel == target or ((triggered or (not target)) and FindingScopeSpecification.__is_owned_or_unknown(finding, conversation_id, owners)))
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__persist_review_index()`
	# @used-by :meth:`FindingScopeSpecification.__is_owned_or_unknown()`
	# @used-by :meth:`FindingScopeSpecification.__same_round()`
	@staticmethod
	def finding_owner(finding: Mapping[str, Any], owners: Mapping[str, Any]) -> str:
		return FindingScopeSpecification.__norm(finding.get('parent_id') or owners.get(str(finding.get('review_id') or '')))
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__update_approved_state()`
	@staticmethod
	def is_superseded_by_approval(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, covered_rels: Collection[str], owners: Mapping[str, Any]) -> bool:
		kind = pkg.get('subject_kind')
		issue = FindingScopeSpecification.__norm(pkg.get('issue_url'))
		same_issue = FindingScopeSpecification.__norm(finding.get('issue_url')) == issue
		same_kind = finding.get('subject_kind') == kind
		by_module = 'code_diff' == kind and same_kind and finding.get('target') in covered_rels and FindingScopeSpecification.__same_repo_scope(finding, pkg) and same_issue
		by_issue = bool(issue) and same_issue and same_kind and ('code_diff' != kind or (not FindingScopeSpecification.__is_module_target(finding.get('target'))))
		return finding.get('subject_sha256') == pkg.get('subject_sha256') or by_module or by_issue or FindingScopeSpecification.__same_round(finding, pkg, parent_id, owners)
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__update_rejected_state()`
	@staticmethod
	def is_superseded_by_rejection(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, owners: Mapping[str, Any]) -> bool:
		return finding.get('subject_sha256') == pkg.get('subject_sha256') or FindingScopeSpecification.__same_round(finding, pkg, parent_id, owners)
