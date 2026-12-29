# 2026-11-28 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from pathlib import Path
from typing import Any
import json
import re
import tempfile
from Df.Harness.Issue.RepoLocator import RepoLocator
from Df.Harness.lib.path_resolve import dfh_var_value
# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
from Df.Harness.lib.path_template import dfh_is_linked
from Df.Harness.lib.worktree import dfh_git_config_file
# 2026-11-28 "Recognize cross-repo approved arch-auditor receipts in Enforcement.verify_staged": https://github.com/dmitry-ai/harness/issues/467
class RepoReceiptSpecification:
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	__AUTO_REPO_KINDS = frozenset({'code_diff', 'design'})
	__GITHUB_URL_RE = re.compile(r'github\.com[:/]([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+?)(?:\.git)?(?:[\s/#]|$)', re.I)
	__ISSUE_SLUG_RE = re.compile(r'^https://github\.com/([A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+)/issues/\d+(?:#.*)?$', re.I)
	__ORIGIN_BLOCK_RE = re.compile(r'(?ms)^\[remote\s+"origin"\][^\[]*')
	# 2026-12-13 "Resolve bound workspace arch-reviews index for cross-project commits": https://github.com/dmitry-ai/harness/issues/706
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.evaluate_pre_tool_use()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.verify_staged()`
	def load_scoped_index(self, repo: Path | None, local_idx_paths: list[Path], *, extra_cross_roots: tuple[Path, ...] | list[Path]=()) -> tuple[dict[str, Any], list[Path]]:
		slug = RepoReceiptSpecification.repo_slug(repo)
		# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
		# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
		# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
		# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
		merged: dict[str, Any] = {'accepted_adr_precedents': {}, 'approved_modules': {}, 'approved_subjects': {}, 'convergence_ledgers': {}, 'open_findings': [], 'scoped_boundary_rulings': {}}
		roots: list[Path] = []
		loaded: set[str] = set()
		for idx_p in local_idx_paths:
			RepoReceiptSpecification.__merge_local_index(idx_p, slug, loaded, merged, roots)
		RepoReceiptSpecification.__merge_harness_index(repo, slug, loaded, merged, roots)
		for x_root in extra_cross_roots:
			RepoReceiptSpecification.__merge_cross_root(repo, slug, x_root, loaded, merged, roots)
		return (merged, roots)
	# @used-by :meth:`RepoReceiptSpecification.__merge_cross_root()`
	@staticmethod
	def __is_in_tempdir(path: Path) -> bool:
		try:
			r = Path(path).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			r = False
		return r
	# @used-by :meth:`RepoReceiptSpecification.__merge_entries()`
	# @used-by :meth:`RepoReceiptSpecification.__merge_issue_map()`
	# @used-by :meth:`RepoReceiptSpecification.__merge_modules()`
	@staticmethod
	def __matches_entry(issue_url: Any, slug: str | None, *, cross_repo: bool) -> bool:
		entry_slug = RepoReceiptSpecification.issue_slug(issue_url)
		if cross_repo:
			r = None is not slug and entry_slug == slug
		elif None is slug:
			r = True
		else:
			r = None is entry_slug or entry_slug == slug
		return r
	# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
	# @used-by :meth:`RepoReceiptSpecification.__merge_entries()`
	@staticmethod
	def __merge_issue_map(dest: dict[str, Any], raw: dict[str, Any] | None, slug: str | None, *, cross_repo: bool) -> None:
		for key, item in (raw or {}).items():
			if isinstance(item, dict) and RepoReceiptSpecification.__matches_entry(item.get('issue_url'), slug, cross_repo=cross_repo):
				dest[key] = item
	# @used-by :meth:`RepoReceiptSpecification.__merge_cross_root()`
	# @used-by :meth:`RepoReceiptSpecification.__merge_local_index()`
	@staticmethod
	def __merge_entries(merged: dict[str, Any], data: dict[str, Any], slug: str | None, *, cross_repo: bool) -> None:
		RepoReceiptSpecification.__merge_issue_map(merged['approved_subjects'], data.get('approved_subjects'), slug, cross_repo=cross_repo)
		for item in data.get('open_findings') or ():
			if isinstance(item, dict) and RepoReceiptSpecification.__matches_entry(item.get('issue_url'), slug, cross_repo=cross_repo):
				merged['open_findings'].append(item)
		# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
		merged.setdefault('review_owners', {}).update(RepoReceiptSpecification.review_owners(data))
		# 2026-12-07 "Remove ARCH-THRASH-GATE and ThrashCircuitState circuit breaker": https://github.com/dmitry-ai/harness/issues/569
		# 2026-12-07 "Add artifact-scoped epistemic convergence ledger and non-locking remediation gate": https://github.com/dmitry-ai/harness/issues/573
		RepoReceiptSpecification.__merge_issue_map(merged.setdefault('convergence_ledgers', {}), data.get('convergence_ledgers'), slug, cross_repo=cross_repo)
		# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
		RepoReceiptSpecification.__merge_issue_map(merged.setdefault('accepted_adr_precedents', {}), data.get('accepted_adr_precedents'), slug, cross_repo=cross_repo)
		# 2026-12-22 "Implement PivotSupersessionSpecification and ScopedBoundaryRulingSpecification with hash integration": https://github.com/dmitry-ai/harness/issues/822
		RepoReceiptSpecification.__merge_issue_map(merged.setdefault('scoped_boundary_rulings', {}), data.get('scoped_boundary_rulings'), slug, cross_repo=cross_repo)
		RepoReceiptSpecification.__merge_modules(merged['approved_modules'], data.get('approved_modules') or {}, slug, cross_repo=cross_repo)
	# 2026-12-13 "Resolve bound workspace arch-reviews index for cross-project commits": https://github.com/dmitry-ai/harness/issues/706
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`RepoReceiptSpecification.__merge_cross_root()`
	@staticmethod
	def __find_cross_index_file(cand_root: Path) -> Path | None:
		r: Path | None = None
		if not dfh_is_linked(cand_root):
			c_res = cand_root.resolve()
			cands = [c_res / '\ua616/data/arch-reviews/index.json', c_res / '_/\ua616/data/arch-reviews/index.json']
			if c_res.name in ('code', '_'):
				cands.append(c_res.parent / '_/\ua616/data/arch-reviews/index.json')
			r = next((p for p in cands if (not dfh_is_linked(p)) and p.is_file()), None)
		return r
	# @used-by :meth:`RepoReceiptSpecification.__merge_cross_root()`
	# @used-by :meth:`RepoReceiptSpecification.__merge_local_index()`
	@staticmethod
	def __resolve_index_root(idx_p: Path) -> Path:
		base = idx_p.parents[3].resolve()
		return base.parent if '_' == base.name and 4 < len(idx_p.parents) else base
	# @used-by :meth:`RepoReceiptSpecification.__merge_modules()`
	# @used-by :meth:`RepoReceiptSpecification.__put_if_newer()`
	# @used-by :meth:`RepoReceiptSpecification.merge_approved_modules()`
	@staticmethod
	def __should_replace_module(existing: Any, candidate: dict[str, Any]) -> bool:
		if not isinstance(existing, dict):
			r = True
		else:
			r = str(candidate.get('recorded_at') or '').strip() > str(existing.get('recorded_at') or '').strip()
		return r
	# 2026-12-13 "Resolve bound workspace arch-reviews index for cross-project commits": https://github.com/dmitry-ai/harness/issues/706
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`RepoReceiptSpecification.__merge_harness_index()`
	# @used-by :meth:`RepoReceiptSpecification.load_scoped_index()`
	@staticmethod
	def __merge_cross_root(repo: Path | None, slug: str | None, cand_root: Path | None, loaded: set[str], merged: dict[str, Any], roots: list[Path]) -> None:
		if None is not slug and None is not cand_root and None is not repo:
			idx_p = RepoReceiptSpecification.__find_cross_index_file(cand_root)
			if None is not idx_p:
				idx_res = idx_p.resolve()
				idx_root = RepoReceiptSpecification.__resolve_index_root(idx_res)
				temp_ok = (not RepoReceiptSpecification.__is_in_tempdir(repo)) or RepoReceiptSpecification.__is_in_tempdir(idx_root)
				if temp_ok and str(idx_res).lower() not in loaded:
					c_data = RepoReceiptSpecification.__read_index(idx_res)
					if None is not c_data:
						loaded.add(str(idx_res).lower())
						if idx_root not in roots:
							roots.append(idx_root)
						RepoReceiptSpecification.__merge_entries(merged, c_data, slug, cross_repo=True)
	# 2026-12-13 "Resolve bound workspace arch-reviews index for cross-project commits": https://github.com/dmitry-ai/harness/issues/706
	# 2026-12-14 "Complete cross-repo arch Evaluator scoping and retire BoundWorkspaceResolver": https://github.com/dmitry-ai/harness/issues/725
	# @used-by :meth:`RepoReceiptSpecification.load_scoped_index()`
	@staticmethod
	def __merge_local_index(idx_p: Path, slug: str | None, loaded: set[str], merged: dict[str, Any], roots: list[Path]) -> None:
		if not dfh_is_linked(idx_p):
			idx_res = idx_p.resolve()
			if str(idx_res).lower() not in loaded:
				data = RepoReceiptSpecification.__read_index(idx_res)
				if None is not data:
					root_p = RepoReceiptSpecification.__resolve_index_root(idx_res)
					if root_p not in roots:
						roots.append(root_p)
					loaded.add(str(idx_res).lower())
					RepoReceiptSpecification.__merge_entries(merged, data, slug, cross_repo=False)
	# @used-by :meth:`RepoReceiptSpecification.load_scoped_index()`
	@staticmethod
	def __merge_harness_index(repo: Path | None, slug: str | None, loaded: set[str], merged: dict[str, Any], roots: list[Path]) -> None:
		RepoReceiptSpecification.__merge_cross_root(repo, slug, RepoReceiptSpecification.harness_arch_root(), loaded, merged, roots)
	# @used-by :meth:`RepoReceiptSpecification.__merge_entries()`
	@staticmethod
	def __merge_modules(dest: dict[str, Any], raw_mods: dict[str, Any], slug: str | None, *, cross_repo: bool) -> None:
		for raw_key, item in raw_mods.items():
			if not isinstance(item, dict):
				continue
			if '::' in raw_key:
				scope_part, bare_rel = raw_key.split('::', 1)
				if None is not slug and scope_part.lower() == slug and RepoReceiptSpecification.__should_replace_module(dest.get(bare_rel), item):
					dest[bare_rel] = item
			# 2026-12-13 "Preserve matching-slug bare approved_modules in cross-root RepoReceiptSpecification merges": https://github.com/dmitry-ai/harness/issues/712
			elif RepoReceiptSpecification.__matches_entry(item.get('issue_url'), slug, cross_repo=cross_repo) and RepoReceiptSpecification.__should_replace_module(dest.get(raw_key), item):
				dest[raw_key] = item
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`RepoReceiptSpecification.merge_approved_modules()`
	@staticmethod
	def __merge_bare_module(dest: dict[str, Any], raw_key: str, item: dict[str, Any], bare_scopes: dict[str, dict[str, Any]]) -> None:
		RepoReceiptSpecification.__put_if_newer(dest, raw_key, item)
		sc = RepoReceiptSpecification.issue_slug(item.get('issue_url'))
		if sc:
			sc_k = f'{sc}::{raw_key}'
			RepoReceiptSpecification.__put_if_newer(bare_scopes, sc_k, item)
			if sc_k in dest:
				RepoReceiptSpecification.__put_if_newer(dest, sc_k, item)
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`RepoReceiptSpecification.__merge_bare_module()`
	# @used-by :meth:`RepoReceiptSpecification.merge_approved_modules()`
	@staticmethod
	def __put_if_newer(dest: dict[str, Any], key: str, item: dict[str, Any]) -> None:
		if RepoReceiptSpecification.__should_replace_module(dest.get(key), item):
			dest[key] = item
	# @used-by :meth:`RepoReceiptSpecification.__merge_cross_root()`
	# @used-by :meth:`RepoReceiptSpecification.__merge_local_index()`
	@staticmethod
	def __read_index(idx_p: Path) -> dict[str, Any] | None:
		r: dict[str, Any] | None = None
		if (not dfh_is_linked(idx_p)) and idx_p.is_file():
			try:
				parsed = json.loads(idx_p.read_text(encoding='utf-8'))
				if isinstance(parsed, dict):
					r = parsed
			except (OSError, ValueError):
				r = None
		return r
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# @used-by :meth:`RepoReceiptSpecification.resolve_default_repo()`
	@staticmethod
	def __sole_workspace_repo(root: Path) -> Path | None:
		from agent_tools.path_registry import project_paths
		cands: list[Path] = []
		try:
			for p in project_paths(root, exact_root=True).code_repos:
				rp = Path(p).resolve()
				if rp.is_dir() and rp not in cands:
					cands.append(rp)
		except (OSError, ValueError):
			pass
		return cands[0] if 1 == len(cands) else None
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__resolve_harness_repo()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.iter_candidate_storage_roots()`
	# @used-by :meth:`RepoReceiptSpecification.__merge_harness_index()`
	@staticmethod
	def harness_arch_root() -> Path | None:
		try:
			raw = dfh_var_value('HARNESS_ROOT')
			r: Path | None = Path(raw).resolve() if raw else None
		except (KeyError, OSError, ValueError):
			r = None
		return r
	# @used-by :meth:`Df.Harness.Arch.AuditReportReceiptLedger.AuditReportReceiptLedger.__collect_approved_and_roots()`
	# @used-by :meth:`Df.Harness.Arch.AuditReportReceiptLedger.AuditReportReceiptLedger.__digest_matches()`
	# @used-by :meth:`Df.Harness.Arch.FindingScopeSpecification.FindingScopeSpecification.__same_repo_scope()`
	# @used-by :meth:`Df.Harness.Arch.FindingScopeSpecification.FindingScopeSpecification.__unified_design_supersedes()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.module_scope()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__select_default_or_slug()`
	# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.supersedes()`
	# @used-by :meth:`RepoReceiptSpecification.__matches_entry()`
	# @used-by :meth:`RepoReceiptSpecification.__merge_bare_module()`
	@staticmethod
	def issue_slug(issue_url: Any) -> str | None:
		m = RepoReceiptSpecification.__ISSUE_SLUG_RE.match(str(issue_url or '').strip())
		return m.group(1).lower() if None is not m else None
	# 2026-12-28
	# "Implement AuditReportReceiptLedger proxy for informational audit reports":
	# https://github.com/dmitry-ai/harness/issues/1159
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.load_merged_index()`
	# @used-by tests/101–120/110.py::T110::t6
	@staticmethod
	def merge_approved_modules(dest: dict[str, Any], raw_mods: dict[str, Any], bare_scopes: dict[str, dict[str, Any]]) -> None:
		for raw_key, item in (raw_mods or {}).items():
			if not isinstance(item, dict):
				continue
			if '::' in raw_key:
				scope_p, bare_rel = raw_key.split('::', 1)
				norm_k = f'{scope_p.strip().lower()}::{bare_rel}'
				cand = bare_scopes[norm_k] if norm_k in bare_scopes and (not RepoReceiptSpecification.__should_replace_module(bare_scopes[norm_k], item)) else item
				RepoReceiptSpecification.__put_if_newer(dest, norm_k, cand)
				RepoReceiptSpecification.__put_if_newer(dest, bare_rel, cand)
			else:
				RepoReceiptSpecification.__merge_bare_module(dest, raw_key, item, bare_scopes)
	# @used-by :meth:`Df.Harness.Arch.EvidenceMementoHydrator.EvidenceMementoHydrator.hydrate()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__select_default_or_slug()`
	# @used-by :meth:`RepoReceiptSpecification.load_scoped_index()`
	@staticmethod
	def repo_slug(repo: Path | None) -> str | None:
		r: str | None = None
		if None is not repo:
			cfg_file = dfh_git_config_file(Path(repo))
			if cfg_file.is_file():
				try:
					text = cfg_file.read_text(encoding='utf-8', errors='replace')
				except OSError:
					text = ''
				m_blk = RepoReceiptSpecification.__ORIGIN_BLOCK_RE.search(text)
				m_url = RepoReceiptSpecification.__GITHUB_URL_RE.search(m_blk.group(0)) if None is not m_blk else None
				r = m_url.group(1).lower() if None is not m_url else None
			if None is r:
				slugs = RepoLocator.extract_config_slugs(Path(repo))
				r = slugs[0].lower() if slugs else None
		return r
	# 2026-12-07 "Implement Tier-0 static symbol contract compiler for arch-prepare": https://github.com/dmitry-ai/harness/issues/575
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__select_default_or_slug()`
	@staticmethod
	def resolve_default_repo(root: Path | str | None, repo: Path | str | None, *, kind: str) -> Path | None:
		if None is not repo and str(repo).strip():
			r: Path | None = Path(repo).resolve()
		elif kind not in RepoReceiptSpecification.__AUTO_REPO_KINDS or None is root:
			r = None
		else:
			r = RepoReceiptSpecification.__sole_workspace_repo(Path(root))
		return r
	# 2026-12-01 "Clear superseded null-issue response findings in ReviewStore.__update_approved_state": https://github.com/dmitry-ai/harness/issues/491
	# @used-by :meth:`Df.Harness.Arch.AuditReportReceiptLedger.AuditReportReceiptLedger.__build_ledger_ctx()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__index_owners()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.load_merged_index()`
	# @used-by :meth:`Df.Harness.Arch.ResponseUnitDigestSpecification.ResponseUnitDigestSpecification.is_satisfied_by()`
	# @used-by :meth:`Df.Harness.Arch.ReviewLedgerWriter.ReviewLedgerWriter.persist_review_index()`
	# @used-by :meth:`Df.Harness.Arch.SiblingSupersessionSpecification.SiblingSupersessionSpecification.is_superseded_by_same_issue_approval()`
	# @used-by :meth:`RepoReceiptSpecification.__merge_entries()`
	@staticmethod
	def review_owners(data: dict[str, Any]) -> dict[str, str]:
		return {str(rev['review_id']): str(rev.get('parent_id') or '') for rev in data.get('reviews') or () if isinstance(rev, dict) and rev.get('review_id')}