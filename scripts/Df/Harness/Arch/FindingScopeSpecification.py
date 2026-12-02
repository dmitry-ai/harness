# 2026-12-01 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Tdd.CodeClassifier import CodeClassifier
from collections.abc import Collection, Mapping
from pathlib import Path
from typing import Any
import os
import re
# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
class FindingScopeSpecification:
	__HOOK_DIRS = frozenset({'git_hooks', 'hooks'})
	__PATH_TOKEN_RE = re.compile(r'[A-Za-z0-9_.\-/\\\u2c0f\u227b\u2655\u26ef\ua616\ua66e\U0001f56e]+')
	__ROUND_KINDS = frozenset({'design', 'response'})
	__SKIP_DIRS = CodeClassifier.SKIP_SCAN_DIRS | frozenset({'.agents'})
	__URL_RE = re.compile(r'https?://\S+', re.I)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__is_module_target()`
	# @used-by :meth:`FindingScopeSpecification.__target_modules_covered()`
	# @used-by :meth:`FindingScopeSpecification.target_matches()`
	@staticmethod
	def __extract_module_targets(target: Any) -> tuple[str, ...]:
		cleaned = FindingScopeSpecification.__URL_RE.sub(' ', str(target or ''))
		seen: list[str] = []
		for raw_tok in FindingScopeSpecification.__PATH_TOKEN_RE.findall(cleaned):
			tok = FindingScopeSpecification.__norm_rel(raw_tok.strip('`"\'(),;:[]{}').rstrip('.'))
			if tok and FindingScopeSpecification.__is_code_token(tok) and tok not in seen:
				seen.append(tok)
		return tuple(seen)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__extract_module_targets()`
	@staticmethod
	def __is_code_token(tok: str) -> bool:
		p = Path(tok)
		parts_low = [part.lower() for part in p.parts]
		if any((part in FindingScopeSpecification.__SKIP_DIRS for part in parts_low)):
			r = False
		else:
			name_low = p.name.lower()
			suffix = p.suffix.lower() or (name_low if name_low.startswith('.') and ('/' in tok or '.dockerfile' == name_low) else '')
			is_hook = (not suffix) and name_low in CodeClassifier.GIT_HOOK_SCRIPT_NAMES and any((seg in FindingScopeSpecification.__HOOK_DIRS for seg in parts_low[:-1]))
			r = suffix in CodeClassifier.SOFTWARE_CODE_SUFFIXES or name_low in CodeClassifier.EXTENSIONLESS_CODE_NAMES or is_hook
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.applies_to_commit()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	@staticmethod
	def __is_disjoint_code_diff(finding: Mapping[str, Any], repo_root: Path | str | None) -> bool:
		f_repo = FindingScopeSpecification.__norm_repo(finding.get('target_repo'))
		r_repo = FindingScopeSpecification.__norm_repo(repo_root)
		return 'code_diff' == finding.get('subject_kind') and bool(f_repo) and bool(r_repo) and f_repo != r_repo
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __is_module_target(target: Any) -> bool:
		return bool(FindingScopeSpecification.__extract_module_targets(target))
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
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	@staticmethod
	def __is_strictly_owned(finding: Mapping[str, Any], conversation_id: str | None, owners: Mapping[str, Any]) -> bool:
		owner = FindingScopeSpecification.finding_owner(finding, owners)
		cid = FindingScopeSpecification.__norm(conversation_id)
		return bool(cid) and bool(owner) and cid == owner
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__target_modules_covered()`
	@staticmethod
	def __mod_covered(mod: str, covered: set[str], repo_root: Path | str | None) -> bool:
		covered_cf = {rel.casefold() for rel in covered}
		mod_cf = mod.casefold()
		if '/' in mod_cf:
			r = mod_cf in covered_cf
		else:
			repo_hits = {hit.casefold() for hit in FindingScopeSpecification.__repo_basename_matches(repo_root, mod)}
			r = repo_hits.issubset(covered_cf) if repo_hits else any((FindingScopeSpecification.__mod_matches_rel(mod, crel) for crel in covered))
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__mod_covered()`
	# @used-by :meth:`FindingScopeSpecification.target_matches()`
	@staticmethod
	def __mod_matches_rel(mod: str, rel: str) -> bool:
		mod_cf, rel_cf = (mod.casefold(), rel.casefold())
		return mod_cf == rel_cf or ('/' not in mod_cf and rel_cf.endswith(f'/{mod_cf}'))
	# @used-by :meth:`FindingScopeSpecification.__is_owned_or_unknown()`
	# @used-by :meth:`FindingScopeSpecification.__is_strictly_owned()`
	# @used-by :meth:`FindingScopeSpecification.__same_code_diff_round()`
	# @used-by :meth:`FindingScopeSpecification.__same_round()`
	# @used-by :meth:`FindingScopeSpecification.finding_owner()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __norm(value: Any) -> str:
		return str(value or '').strip().lower()
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__extract_module_targets()`
	# @used-by :meth:`FindingScopeSpecification.__target_modules_covered()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	# @used-by :meth:`FindingScopeSpecification.target_matches()`
	@staticmethod
	def __norm_rel(value: Any) -> str:
		r = str(value or '').strip().replace('\\', '/')
		while r.startswith('./') or r.startswith('/'):
			r = r[2:] if r.startswith('./') else r[1:]
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__is_disjoint_code_diff()`
	# @used-by :meth:`FindingScopeSpecification.__same_code_diff_round()`
	# @used-by :meth:`FindingScopeSpecification.__same_repo_scope()`
	@staticmethod
	def __norm_repo(value: Any) -> str:
		if None is value:
			r = ''
		elif isinstance(value, Path):
			r = value.resolve().as_posix().rstrip('/').casefold()
		else:
			r = str(value).strip().replace('\\', '/').rstrip('/').casefold()
		return r
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__mod_covered()`
	@staticmethod
	def __repo_basename_matches(repo_root: Path | str | None, basename: str) -> set[str]:
		hits: set[str] = set()
		base = Path(str(repo_root)) if repo_root else None
		if None is not base and base.is_dir():
			target_cf = basename.casefold()
			for dirpath, dirnames, filenames in os.walk(base):
				dirnames[:] = [d for d in dirnames if d.lower() not in FindingScopeSpecification.__SKIP_DIRS]
				rel_dir = Path(dirpath).relative_to(base).as_posix()
				prefix = '' if '.' == rel_dir else f'{rel_dir}/'
				hits.update((f'{prefix}{fn}' for fn in filenames if fn.casefold() == target_cf))
		return hits
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_rejection()`
	@staticmethod
	def __same_code_diff_round(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, owners: Mapping[str, Any], covered_rels: Collection[str] | None) -> bool:
		kind = pkg.get('subject_kind')
		owner = FindingScopeSpecification.finding_owner(finding, owners)
		same_owner = bool(owner) and FindingScopeSpecification.__norm(parent_id) == owner
		same_issue = FindingScopeSpecification.__norm(finding.get('issue_url')) == FindingScopeSpecification.__norm(pkg.get('issue_url'))
		same_repo = FindingScopeSpecification.__norm_repo(finding.get('target_repo')) == FindingScopeSpecification.__norm_repo(pkg.get('target_repo'))
		rels = set((pkg.get('module_hashes') or {}).keys()) if None is covered_rels else covered_rels
		covered = FindingScopeSpecification.__target_modules_covered(finding.get('target'), rels, repo_root=pkg.get('target_repo') or finding.get('target_repo'))
		return 'code_diff' == kind and kind == finding.get('subject_kind') and same_owner and same_issue and same_repo and covered
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __same_repo_scope(finding: Mapping[str, Any], pkg: Mapping[str, Any]) -> bool:
		f_slug = RepoReceiptSpecification.issue_slug(finding.get('issue_url'))
		p_slug = RepoReceiptSpecification.issue_slug(pkg.get('issue_url'))
		if (None is not f_slug or None is not p_slug) and f_slug != p_slug:
			r = False
		elif None is not finding.get('target_repo') or None is not pkg.get('target_repo'):
			r = FindingScopeSpecification.__norm_repo(finding.get('target_repo')) == FindingScopeSpecification.__norm_repo(pkg.get('target_repo'))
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
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.applies_to_commit()`
	@staticmethod
	def __target_matches_any(target: Any, rels: Collection[str]) -> bool:
		return any((FindingScopeSpecification.target_matches(target, rel) for rel in rels))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`FindingScopeSpecification.__same_code_diff_round()`
	# @used-by :meth:`FindingScopeSpecification.is_superseded_by_approval()`
	@staticmethod
	def __target_modules_covered(target: Any, covered_rels: Collection[str], *, repo_root: Path | str | None=None) -> bool:
		covered = {rel for rel in (FindingScopeSpecification.__norm_rel(item) for item in covered_rels) if rel}
		return bool(covered) and all((FindingScopeSpecification.__mod_covered(mod, covered, repo_root) for mod in FindingScopeSpecification.__extract_module_targets(target)))
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__commit_finding_messages()`
	@staticmethod
	def applies_to_commit(finding: Mapping[str, Any], conversation_id: str | None, staged_rels: Collection[str], owners: Mapping[str, Any], *, repo_root: Path | str | None=None) -> bool:
		applicable = (not FindingScopeSpecification.__is_response(finding)) and (not FindingScopeSpecification.__is_disjoint_code_diff(finding, repo_root))
		return applicable and (FindingScopeSpecification.__target_matches_any(finding.get('target'), staged_rels) or FindingScopeSpecification.__is_owned_or_unknown(finding, conversation_id, owners))
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.blocking_findings()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	@staticmethod
	def applies_to_response(finding: Mapping[str, Any], conversation_id: str | None, owners: Mapping[str, Any]) -> bool:
		return FindingScopeSpecification.__is_owned_or_unknown(finding, conversation_id, owners)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_against_index()`
	@staticmethod
	def applies_to_write(finding: Mapping[str, Any], conversation_id: str | None, rel: str, triggered: bool, owners: Mapping[str, Any], *, repo_root: Path | str | None=None) -> bool:
		target = finding.get('target')
		remediating = 'code_diff' == finding.get('subject_kind') and FindingScopeSpecification.__is_strictly_owned(finding, conversation_id, owners)
		applicable = (not FindingScopeSpecification.__is_response(finding)) and (not FindingScopeSpecification.__is_disjoint_code_diff(finding, repo_root)) and (not remediating)
		return applicable and (FindingScopeSpecification.target_matches(target, rel) or ((triggered or (not target)) and FindingScopeSpecification.__is_owned_or_unknown(finding, conversation_id, owners)))
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__persist_review_index()`
	# @used-by :meth:`FindingScopeSpecification.__is_owned_or_unknown()`
	# @used-by :meth:`FindingScopeSpecification.__is_strictly_owned()`
	# @used-by :meth:`FindingScopeSpecification.__same_code_diff_round()`
	# @used-by :meth:`FindingScopeSpecification.__same_round()`
	@staticmethod
	def finding_owner(finding: Mapping[str, Any], owners: Mapping[str, Any]) -> str:
		return FindingScopeSpecification.__norm(finding.get('parent_id') or owners.get(str(finding.get('review_id') or '')))
	# 2026-12-01 "Implement FindingScopeSpec and conversation-scoped open_findings enforcement": https://github.com/dmitry-ai/harness/issues/459
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__update_approved_state()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_case_insensitive_module_matching_and_basename_coverage()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_dotfile_entrypoints_and_dockerfile_match_code_classifier()`
	@staticmethod
	def is_superseded_by_approval(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, covered_rels: Collection[str], owners: Mapping[str, Any]) -> bool:
		kind = pkg.get('subject_kind')
		issue = FindingScopeSpecification.__norm(pkg.get('issue_url'))
		same_issue = FindingScopeSpecification.__norm(finding.get('issue_url')) == issue
		same_kind = finding.get('subject_kind') == kind
		same_scope = FindingScopeSpecification.__same_repo_scope(finding, pkg)
		has_covered = any((FindingScopeSpecification.__norm_rel(rel) for rel in covered_rels))
		repo_root = pkg.get('target_repo') or finding.get('target_repo')
		by_module = 'code_diff' == kind and same_kind and same_scope and same_issue and FindingScopeSpecification.__is_module_target(finding.get('target')) and FindingScopeSpecification.__target_modules_covered(finding.get('target'), covered_rels, repo_root=repo_root)
		by_issue = bool(issue) and same_issue and same_kind and ('code_diff' != kind or (has_covered and same_scope and (not FindingScopeSpecification.__is_module_target(finding.get('target')))))
		return finding.get('subject_sha256') == pkg.get('subject_sha256') or by_module or by_issue or FindingScopeSpecification.__same_round(finding, pkg, parent_id, owners) or FindingScopeSpecification.__same_code_diff_round(finding, pkg, parent_id, owners, covered_rels)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__update_rejected_state()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_review_store_collect_modules_preserves_dotfile_and_forwards_rejection_covered_rels()`
	@staticmethod
	def is_superseded_by_rejection(finding: Mapping[str, Any], pkg: Mapping[str, Any], parent_id: str | None, owners: Mapping[str, Any], *, covered_rels: Collection[str] | None=None) -> bool:
		return finding.get('subject_sha256') == pkg.get('subject_sha256') or FindingScopeSpecification.__same_round(finding, pkg, parent_id, owners) or FindingScopeSpecification.__same_code_diff_round(finding, pkg, parent_id, owners, covered_rels)
	# 2026-12-02 "Fix FindingScopeSpecification code_diff scoping and supersession": https://github.com/dmitry-ai/harness/issues/529
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_against_index()`
	# @used-by :meth:`FindingScopeSpecification.__target_matches_any()`
	# @used-by :meth:`FindingScopeSpecification.applies_to_write()`
	# @used-by :meth:`test_arch_finding_supersession.FindingSupersessionTests.test_code_diff_dotfile_entrypoints_and_dockerfile_match_code_classifier()`
	@staticmethod
	def target_matches(target: Any, rel: str | None) -> bool:
		rel_norm = FindingScopeSpecification.__norm_rel(rel)
		if not rel_norm:
			r = False
		else:
			targets = FindingScopeSpecification.__extract_module_targets(target)
			r = any((FindingScopeSpecification.__mod_matches_rel(mod, rel_norm) for mod in targets)) or FindingScopeSpecification.__norm_rel(target).casefold() == rel_norm.casefold()
		return r
