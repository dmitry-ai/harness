# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
from __future__ import annotations
from collections.abc import Iterable, Iterator, Sequence
from pathlib import Path
from typing import Any
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
from Df.Harness.Arch.RepoReceiptSpecification import RepoReceiptSpecification
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.ReviewPackageState import ReviewPackageState
from Df.Harness.Issue.RepoLocator import RepoLocator
from Df.Harness.Platform.Antigravity.ParentBindingSpecification import ParentBindingSpecification
from Df.Harness.lib.ag_inputs import dfh_antigravity_paths, dfh_workspace_context
from Df.Harness.lib.path_resolve import dfh_load_registry
from Df.Harness.lib.path_state import OVERLAY_REVERSE_MAP
from Df.Harness.lib.path_template import dfh_is_linked
from agent_tools.path_registry import project_paths
import hashlib
import json
import re
class ReviewStorageRouter:
	__ISSUE_URL_RE = re.compile(r'https://github\.com/[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+/issues/\d+', re.I)
	__PKG_MARKERS = ('/_/\ua616/data/arch-reviews/packages/', '/\ua616/data/arch-reviews/packages/')
	__REPO_SCOPED_KINDS = frozenset({'adr_precedent', 'code_diff', 'design'})
	# @used-by :meth:`ReviewStorageRouter.resolve_prepare_roots()`
	@classmethod
	def __discover_active_session_root(cls, storage_root: Path, parent_id: str, *, platform: str | None, instance: str | None, backend: Path | None) -> Path | None:
		r: Path | None = None
		try:
			paths = dfh_antigravity_paths(backend=backend, instance=instance, conversation_id=parent_id)
			ctxs = dfh_workspace_context(Path(paths['backend_dir']), parent_id, paths=paths)
			other = [c for c in cls.__yield_new([Path(p) for _, p, _ in ctxs if isinstance(p, str) and p.strip()], storage_root, set()) if c != storage_root]
			if 1 == len(other):
				ParentBindingSpecification.validate_if_present(other[0], parent_id, platform=platform, instance=instance, backend=backend, role='ARCH')
				r = other[0]
		except (OSError, ValueError):
			r = None
		return r
	# @used-by :meth:`ReviewStorageRouter.resolve_target_repo()`
	@classmethod
	def __extract_artifact_repo(cls, artifact_key: str | None, session_root: Path | None) -> Path | None:
		r: Path | None = None
		for seg in (p.strip() for p in str(artifact_key or '').split('::')):
			if not seg or seg in ('local', 'no-issue') or seg.startswith('http'):
				continue
			cand = Path(seg)
			if cand.is_absolute() and dfh_is_linked(cand):
				raise ValueError(f'Linked target_repo refused: {seg}')
			if cand.is_absolute() and cand.is_dir() and cls.__is_temp_compatible(session_root, cand):
				r = cand.resolve()
				break
		return r
	# @used-by :meth:`ReviewStorageRouter.__select_default_or_slug()`
	# @used-by :meth:`ReviewStorageRouter.resolve_storage_root()`
	@classmethod
	def __extract_issue_url(cls, issue_url: str | None, artifact_key: str | None) -> str | None:
		raw = str(issue_url or '').strip()
		m = None if raw else cls.__ISSUE_URL_RE.search(str(artifact_key or ''))
		return raw or (m.group(0) if None is not m else None)
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`ReviewStorageRouter.locate_dispatched_target()`
	# @used-by :meth:`ReviewStorageRouter.locate_package_root()`
	@staticmethod
	def __find_indexed_entry(root: Path, refs: Sequence[str]) -> tuple[Path, str, dict[str, Any]] | None:
		r: tuple[Path, str, dict[str, Any]] | None = None
		try:
			idx_p = ReviewIndexRepository.index_path(root)
			if (not dfh_is_linked(idx_p)) and idx_p.is_file():
				idx = ReviewIndexRepository.load(root)
				hit = next((h for ref in refs if None is not (h := ReviewPackageState.find_package(idx, ref))), None)
				if None is not hit:
					r = (project_paths(root, exact_root=True).root.resolve(), hit[0], hit[1])
		except (OSError, ValueError):
			r = None
		return r
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`ReviewStorageRouter.extract_root_from_package_ref()`
	# @used-by :meth:`ReviewStorageRouter.locate_dispatched_target()`
	# @used-by :meth:`ReviewStorageRouter.locate_package()`
	# @used-by :meth:`ReviewStorageRouter.locate_package_root()`
	@staticmethod
	def __is_linked_ref(package_ref: str | None) -> bool:
		p = Path(raw) if (raw := str(package_ref or '').strip()) else None
		return None is not p and p.is_absolute() and dfh_is_linked(p)
	# @used-by :meth:`ReviewStorageRouter.__extract_artifact_repo()`
	# @used-by :meth:`ReviewStorageRouter.__resolve_harness_repo()`
	# @used-by :meth:`ReviewStorageRouter.__resolve_repo_by_slug()`
	# @used-by :meth:`ReviewStorageRouter.__session_root_from_pkg()`
	# @used-by :meth:`ReviewStorageRouter.__yield_new()`
	# @used-by :meth:`ReviewStorageRouter.locate_dispatched_target()`
	# @used-by :meth:`ReviewStorageRouter.locate_package()`
	# @used-by :meth:`ReviewStorageRouter.locate_package_root()`
	# @used-by :meth:`ReviewStorageRouter.resolve_storage_root()`
	@staticmethod
	def __is_temp_compatible(base: Path | None, cand: Path | None) -> bool:
		return None is not cand and (None is base or (not RepoOwnerResolver.is_in_tempdir(base)) or RepoOwnerResolver.is_in_tempdir(cand))
	# @used-by :meth:`ReviewStorageRouter.locate_package()`
	@staticmethod
	def __parent_matches(pkg: dict[str, Any], parent_id: str | None) -> bool:
		pkg_pid = str(pkg.get('parent_id') or '').strip()
		return None is parent_id or (not pkg_pid) or pkg_pid.lower() == parent_id.strip().lower()
	# @used-by :meth:`ReviewStorageRouter.locate_dispatched_target()`
	# @used-by :meth:`ReviewStorageRouter.locate_package()`
	@classmethod
	def __read_verified_pkg_in_root(cls, cand: Path, package_ref: str, *, expected_sha: str | None) -> tuple[Path, Path, str, str, dict[str, Any]] | None:
		r: tuple[Path, Path, str, str, dict[str, Any]] | None = None
		resolved = cls.__resolve_unlinked_pkg_path(cand, package_ref)
		if None is not resolved:
			pkg_res, root_res = resolved
			try:
				raw = pkg_res.read_bytes()
				sha = hashlib.sha256(raw).hexdigest()
				if None is expected_sha or (not expected_sha) or sha == expected_sha:
					r = (root_res, pkg_res, pkg_res.relative_to(root_res).as_posix(), sha, json.loads(raw.decode('utf-8')))
			except (OSError, ValueError):
				r = None
		return r
	# @used-by :meth:`ReviewStorageRouter.iter_candidate_storage_roots()`
	@classmethod
	def __registered_discovery_owners(cls, sess: Path) -> list[Path]:
		out: list[Path] = []
		try:
			reg = dfh_load_registry()
			if (not RepoOwnerResolver.is_in_tempdir(sess)) or RepoOwnerResolver.is_in_tempdir(reg.source_path):
				out.extend((Path(p) for p in reg.overlay_discovery_roots if str(p).strip()))
			out.extend((Path(p) for p in OVERLAY_REVERSE_MAP.values() if str(p).strip()))
		except (OSError, ValueError):
			pass
		return out
	# @used-by :meth:`ReviewStorageRouter.__resolve_repo_by_slug()`
	@classmethod
	def __resolve_harness_repo(cls, session_root: Path | None) -> Path | None:
		h_root = RepoReceiptSpecification.harness_arch_root()
		cands = (h_root / '\u2c0f/\u227b/\u2655/\u26ef', h_root / 'code', h_root) if None is not h_root and cls.__is_temp_compatible(session_root, h_root) else ()
		return next((c.resolve() for c in cands if c.is_dir()), None)
	# @used-by :meth:`ReviewStorageRouter.__select_default_or_slug()`
	@classmethod
	def __resolve_repo_by_slug(cls, slug: str, session_root: Path | None) -> Path | None:
		r = cls.__resolve_harness_repo(session_root) if 'dmitry-ai/harness' == slug else None
		if None is r:
			found = RepoLocator().find_local_code_repo(slug, project_root=session_root)
			if None is not found and cls.__is_temp_compatible(session_root, found):
				r = found.resolve()
		return r
	# @used-by :meth:`ReviewStorageRouter.__read_verified_pkg_in_root()`
	@staticmethod
	def __resolve_unlinked_pkg_path(cand: Path, package_ref: str) -> tuple[Path, Path] | None:
		r: tuple[Path, Path] | None = None
		try:
			pkgs_raw = ReviewIndexRepository.arch_dir(cand) / 'packages'
			root_raw = project_paths(cand, exact_root=True).root
			raw_p = Path(package_ref)
			cand_raw = raw_p if raw_p.is_absolute() else (root_raw / package_ref)
			if (not dfh_is_linked(pkgs_raw)) and pkgs_raw.is_dir() and (not dfh_is_linked(cand_raw)) and cand_raw.is_file():
				pkgs_res, pkg_res, root_res = (pkgs_raw.resolve(), cand_raw.resolve(), root_raw.resolve())
				if pkg_res.is_relative_to(pkgs_res) and pkg_res.is_relative_to(root_res):
					r = (pkg_res, root_res)
		except (OSError, ValueError):
			r = None
		return r
	# @used-by :meth:`ReviewStorageRouter.resolve_target_repo()`
	@classmethod
	def __select_default_or_slug(cls, sess: Path | None, kind: str, issue_url: str | None, artifact_key: str | None) -> Path | None:
		default_repo = RepoReceiptSpecification.resolve_default_repo(sess, None, kind='design' if 'adr_precedent' == kind else kind)
		iss_slug = RepoReceiptSpecification.issue_slug(cls.__extract_issue_url(issue_url, artifact_key))
		def_slug = RepoReceiptSpecification.repo_slug(default_repo) if None is not default_repo else None
		if None is iss_slug or (None is not default_repo and def_slug == iss_slug):
			r = default_repo
		else:
			by_slug = cls.__resolve_repo_by_slug(iss_slug, sess)
			r = by_slug if None is not by_slug else (default_repo if None is def_slug else None)
		return r
	# @used-by :meth:`ReviewStorageRouter.locate_dispatched_target()`
	# @used-by :meth:`ReviewStorageRouter.locate_package()`
	@classmethod
	def __session_root_from_pkg(cls, pkg: dict[str, Any], fallback: Path) -> Path:
		raw = str(pkg.get('session_root') or '').strip()
		fb = Path(fallback).resolve()
		cand = Path(raw).resolve() if raw and Path(raw).is_absolute() else None
		return cand if None is not cand and cls.__is_temp_compatible(fb, cand) else fb
	# @used-by :meth:`ReviewStorageRouter.iter_candidate_storage_roots()`
	@staticmethod
	def __workspace_related_owners(sess: Path) -> list[Path | None]:
		out: list[Path | None] = []
		try:
			pp = project_paths(sess, exact_root=True)
			for p in (*pp.code_repos, *pp.auxiliary_repos.values(), *pp.direct_similar_projects):
				out.append(RepoOwnerResolver.resolve_repo_owner(p, allow_registry_scan=False))
		except (OSError, ValueError):
			pass
		return out
	# @used-by :meth:`ReviewStorageRouter.__discover_active_session_root()`
	# @used-by :meth:`ReviewStorageRouter.iter_candidate_storage_roots()`
	@classmethod
	def __yield_new(cls, cands: Iterable[Path | str | None], base: Path | None, seen: set[str]) -> Iterator[Path]:
		for cand in cands:
			raw = str(cand).strip() if None is not cand else ''
			if raw:
				p = Path(raw)
				if cls.__is_temp_compatible(base, p):
					res = p.resolve()
					key = str(res).lower()
					if key not in seen:
						seen.add(key)
						yield res
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_07_real_registry_overlay_discovery_roots_and_no_issue_artifact_key()`
	@classmethod
	def candidate_storage_roots(cls, session_root: Path | str, *, repo: Path | str | None=None, issue_url: str | None=None, package_ref: str | None=None) -> list[Path]:
		return list(cls.iter_candidate_storage_roots(session_root, repo=repo, issue_url=issue_url, package_ref=package_ref))
	# @used-by :meth:`ReviewStorageRouter.iter_candidate_storage_roots()`
	# @used-by :meth:`ReviewStorageRouter.locate_package_root()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
	@classmethod
	def extract_root_from_package_ref(cls, package_ref: str | None) -> Path | None:
		norm = str(package_ref or '').strip().replace('\\', '/')
		r: Path | None = None
		if norm and (not cls.__is_linked_ref(norm)):
			for marker in cls.__PKG_MARKERS:
				if marker in norm and (prefix := norm.split(marker, 1)[0]) and Path(prefix).is_absolute() and (not dfh_is_linked(Path(prefix))):
					r = Path(prefix).resolve()
					break
		return r
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__find_pivot_record()`
	# @used-by :meth:`ReviewStorageRouter.candidate_storage_roots()`
	# @used-by :meth:`ReviewStorageRouter.locate_dispatched_target()`
	# @used-by :meth:`ReviewStorageRouter.locate_package()`
	# @used-by :meth:`ReviewStorageRouter.locate_package_root()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_08_agent_tools_facade_and_lazy_phase1_zero_registry_or_glob_calls()`
	@classmethod
	def iter_candidate_storage_roots(cls, session_root: Path | str, *, repo: Path | str | None=None, issue_url: str | None=None, package_ref: str | None=None) -> Iterator[Path]:
		sess = Path(session_root).resolve()
		seen: set[str] = set()
		has_repo = None is not repo and bool(str(repo).strip())
		if has_repo:
			raw_r = Path(str(repo))
			if dfh_is_linked(raw_r):
				raise ValueError(f'Linked target_repo refused: {repo}')
			yield from cls.__yield_new((RepoOwnerResolver.resolve_repo_owner(raw_r, allow_registry_scan=False), raw_r.resolve()), sess, seen)
		yield from cls.__yield_new((cls.extract_root_from_package_ref(package_ref), sess), sess, seen)
		if has_repo:
			yield from cls.__yield_new((RepoOwnerResolver.resolve_repo_owner(raw_r, allow_registry_scan=True, standalone_fallback=False),), sess, seen)
		if issue_url:
			yield from cls.__yield_new((cls.resolve_storage_root(sess, None, kind='design', issue_url=issue_url),), sess, seen)
		yield from cls.__yield_new((RepoReceiptSpecification.harness_arch_root(),), sess, seen)
		yield from cls.__yield_new(cls.__workspace_related_owners(sess), sess, seen)
		yield from cls.__yield_new(cls.__registered_discovery_owners(sess), sess, seen)
	# 2026-12-14 "Route arch CLI and convergence gate workflows through ReviewStorageRouter": https://github.com/dmitry-ai/harness/issues/723
	# @used-by :meth:`Df.Harness.Arch.DispatchAborter.DispatchAborter.__load_dispatched_target()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
	@classmethod
	def locate_dispatched_target(cls, session_root: Path | str, package_ref: str, parent_id: str, *, repo: Path | str | None=None) -> tuple[Path, Path, str, str, dict[str, Any]]:
		if cls.__is_linked_ref(package_ref):
			raise ValueError(f'Linked architecture review package refused: {package_ref}')
		sess = Path(session_root).resolve()
		hit = next((h for c in cls.iter_candidate_storage_roots(sess, repo=repo, package_ref=package_ref) if None is not (h := cls.__find_indexed_entry(c, (package_ref,))) and cls.__is_temp_compatible(sess, h[0])), None)
		if None is hit:
			raise ValueError(f'Architecture review package not found: {package_ref}')
		cand, pkg_sha, entry = hit
		if ReviewPackageState.DISPATCHED != entry.get('state'):
			raise ValueError(f"Architecture review package is not DISPATCHED (state={entry.get('state')})")
		if entry.get('parent_id') and str(entry['parent_id']).strip().lower() != parent_id.lower():
			raise ValueError('Dispatched architecture review package belongs to a different parent conversation')
		pkg_rel = str(entry.get('package') or '').strip()
		loaded = cls.__read_verified_pkg_in_root(cand, pkg_rel, expected_sha=None)
		if None is loaded or (not cls.__is_temp_compatible(sess, loaded[0])):
			raise ValueError(f'Frozen architecture review package not found: {pkg_rel}')
		if loaded[3] != pkg_sha:
			raise ValueError(f'Frozen architecture review package digest mismatch: {pkg_rel}')
		return (loaded[0], cls.__session_root_from_pkg(loaded[4], sess), loaded[2], pkg_sha, loaded[4])
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.__load_verified_package()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.dispatch_package()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.read_review_input()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.read_pivot_input()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.record_pivot()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_06_symlink_refusal_and_locate_package_root_with_local_client_index()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_09_r1_f1_to_f4_remoteless_default_canonical_dual_root_linked_repo_and_corrupt_cand()`
	@classmethod
	def locate_package(cls, session_root: Path | str, package_ref: str, *, repo: Path | str | None=None, expected_sha: str | None=None, parent_id: str | None=None) -> tuple[Path, Path, Path, str, str, dict[str, Any]]:
		if cls.__is_linked_ref(package_ref):
			raise ValueError(f'Linked architecture review package refused: {package_ref}')
		sess = Path(session_root).resolve()
		fallback: tuple[Path, Path, Path, str, str, dict[str, Any]] | None = None
		r: tuple[Path, Path, Path, str, str, dict[str, Any]] | None = None
		for cand in cls.iter_candidate_storage_roots(sess, repo=repo, package_ref=package_ref):
			loaded = cls.__read_verified_pkg_in_root(cand, package_ref, expected_sha=expected_sha)
			if None is not loaded and cls.__is_temp_compatible(sess, loaded[0]):
				hit = (loaded[0], cls.__session_root_from_pkg(loaded[4], sess), loaded[1], loaded[2], loaded[3], loaded[4])
				if cls.__parent_matches(loaded[4], parent_id):
					r = hit
					break
				fallback = hit if None is fallback else fallback
		r = r if None is not r else fallback
		if None is r:
			raise ValueError(f'Frozen architecture review package not found: {package_ref}')
		return r
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__resolve_root_from_refs()`
	# @used-by :meth:`test_arch_cli_and_gate_storage_routing.ArchCliAndGateStorageRoutingTests.test_05a_r1_f1_f2_real_junction_refusal_in_parser_gate_and_router()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_06_symlink_refusal_and_locate_package_root_with_local_client_index()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_09_r1_f1_to_f4_remoteless_default_canonical_dual_root_linked_repo_and_corrupt_cand()`
	@classmethod
	def locate_package_root(cls, session_root: Path | None, package_refs: Sequence[str]) -> Path | None:
		clean_refs = [ref for ref in package_refs if not cls.__is_linked_ref(ref)]
		r: Path | None = None
		for ref in clean_refs:
			pref = cls.extract_root_from_package_ref(ref)
			hit = cls.__find_indexed_entry(pref, (ref,)) if None is not pref and cls.__is_temp_compatible(session_root, pref) else None
			if None is not hit and cls.__is_temp_compatible(session_root, hit[0]):
				r = hit[0]
				break
		if None is r and None is not session_root and clean_refs:
			for cand in cls.iter_candidate_storage_roots(session_root, package_ref=clean_refs[0]):
				hit = cls.__find_indexed_entry(cand, clean_refs)
				if None is not hit and cls.__is_temp_compatible(session_root, hit[0]):
					r = hit[0]
					break
		return r
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.prepare_package()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.prepare_pivot()`
	@classmethod
	def resolve_prepare_roots(cls, root: Path | str, parent_id: str, *, kind: str, repo: Path | str | None=None, issue_url: str | None=None, platform: str | None=None, instance: str | None=None, backend: Path | None=None) -> tuple[Path, Path, Path | None]:
		sess = Path(root).resolve()
		eff_repo = cls.resolve_target_repo(sess, repo, kind=kind, issue_url=issue_url)
		storage = cls.resolve_storage_root(sess, eff_repo, kind=kind, issue_url=issue_url) if None is not eff_repo else sess
		try:
			ParentBindingSpecification.validate_if_present(sess, parent_id, platform=platform, instance=instance, backend=backend, role='ARCH')
		except ValueError:
			alt = cls.__discover_active_session_root(storage, parent_id, platform=platform, instance=instance, backend=backend) if 'response' != kind and None is not eff_repo and storage == sess else None
			if None is alt:
				raise
			sess = alt
		return (sess, storage, eff_repo)
	# @used-by :meth:`Df.Harness.Arch.AdrPrecedentStore.AdrPrecedentStore.resolve_storage_root()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__collect_turn_index_paths()`
	# @used-by :meth:`Df.Harness.Arch.ModuleBlobStore.ModuleBlobStore.gc_for_worktree()`
	# @used-by :meth:`Df.Harness.Arch.NotPlannedArchiver.NotPlannedArchiver.__resolve_store_root()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStore.ReviewStore.inspect_status()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__pivot_index_paths()`
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_prepare_cmd()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__select_unlinked_store()`
	# @used-by :meth:`ReviewStorageRouter.iter_candidate_storage_roots()`
	# @used-by :meth:`ReviewStorageRouter.resolve_prepare_roots()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_07_real_registry_overlay_discovery_roots_and_no_issue_artifact_key()`
	@classmethod
	def resolve_storage_root(cls, session_root: Path | str, repo: Path | str | None=None, *, kind: str='code_diff', issue_url: str | None=None, artifact_key: str | None=None) -> Path:
		sess = Path(session_root).resolve()
		if 'response' == kind:
			r = sess
		else:
			eff_issue = cls.__extract_issue_url(issue_url, artifact_key)
			target = cls.resolve_target_repo(sess, repo, kind=kind, issue_url=eff_issue, artifact_key=artifact_key)
			owner = RepoOwnerResolver.resolve_repo_owner(target, allow_registry_scan=True, standalone_fallback=False) if None is not target else None
			r = owner if None is not owner and cls.__is_temp_compatible(sess, owner) else sess
		return r
	# @used-by :meth:`Df.Harness.Gate.EpistemicConvergenceGate.EpistemicConvergenceGate.__check_prepare_cmd()`
	# @used-by :meth:`ReviewStorageRouter.resolve_prepare_roots()`
	# @used-by :meth:`ReviewStorageRouter.resolve_storage_root()`
	# @used-by :meth:`test_arch_storage_owner_routing.ArchStorageOwnerRoutingTests.test_09_r1_f1_to_f4_remoteless_default_canonical_dual_root_linked_repo_and_corrupt_cand()`
	@classmethod
	def resolve_target_repo(cls, session_root: Path | str | None, repo: Path | str | None, *, kind: str, issue_url: str | None=None, artifact_key: str | None=None) -> Path | None:
		if kind not in cls.__REPO_SCOPED_KINDS:
			r: Path | None = None
		elif None is not repo and str(repo).strip():
			raw_r = Path(repo)
			if dfh_is_linked(raw_r):
				raise ValueError(f'Linked target_repo refused: {repo}')
			r = raw_r.resolve()
		else:
			sess = Path(session_root).resolve() if None is not session_root and str(session_root).strip() else None
			r = cls.__extract_artifact_repo(artifact_key, sess) or cls.__select_default_or_slug(sess, kind, issue_url, artifact_key)
		return r