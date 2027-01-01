# 2026-12-14 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-14 "Implement RepoOwnerResolver for arbitrary-depth repository owner resolution": https://github.com/dmitry-ai/harness/issues/715
from __future__ import annotations
from pathlib import Path
from Df.Harness.Git.HostPathNormalizer import HostPathNormalizer
import os
import re
import sys
import tempfile
class RepoOwnerResolver:
	__MSYS_DRIVE_RE = re.compile(r'^/([a-zA-Z])/(.*)$')
	__V2_TAIL_SEGS = (('Ⰿ', '≻', '♕', '⛯'), ('Artifacts', '≻', 'Deliverables', '⛯'))
	# @used-by :meth:`RepoOwnerResolver.__parse_gitdir_target()`
	@staticmethod
	def __commondir_main_repo(gdir: Path) -> Path | None:
		r: Path | None = None
		cd_file = gdir / 'commondir'
		if cd_file.is_file():
			try:
				lines = cd_file.read_text(encoding='utf-8', errors='replace').splitlines()
			except OSError:
				lines = []
			first = lines[0].strip() if lines else ''
			if first:
				norm = RepoOwnerResolver.__normalize_git_path(first)
				common = norm.resolve() if norm.is_absolute() else (gdir / norm).resolve()
				r = common.parent.resolve() if '.git' == common.name and 0 < len(common.parents) else common
		return r
	# @used-by :meth:`RepoOwnerResolver.__resolve_with_registry()`
	@classmethod
	def __fetch_registry_reverse_map(cls, anchor: Path, local_idx: int | None, local_hit: Path | None, reg) -> dict:
		from Df.Harness.lib.path_discovery import dfh_refresh_known_overlay_links
		from Df.Harness.lib.path_state import DEFAULT_REGISTRY_FILE, DISCOVERY_STATE, OVERLAY_REVERSE_MAP, dfh_resolve_reverse_map
		if (not cls.is_in_tempdir(anchor)) or cls.is_in_tempdir(reg.source_path):
			r = dfh_resolve_reverse_map(anchor, local_idx, local_hit, reg, DEFAULT_REGISTRY_FILE, DISCOVERY_STATE, OVERLAY_REVERSE_MAP, dfh_refresh_known_overlay_links)
		else:
			r = dict(OVERLAY_REVERSE_MAP)
		return r
	# @used-by :meth:`RepoOwnerResolver.__match_reverse_map()`
	@classmethod
	def __is_temp_compatible(cls, base: Path | None, cand: Path | None) -> bool:
		return None is not cand and (None is base or (not cls.is_in_tempdir(base)) or cls.is_in_tempdir(cand))
	# 2027-01-02
	# "Resolve V3 worktree owners and arch-reviews index paths in RepoOwnerResolver (Slice S3)":
	# https://github.com/dmitry-ai/harness/issues/1669
	# @used-by :meth:`RepoOwnerResolver.arch_dir()`
	# @used-by :meth:`RepoOwnerResolver.index_paths_for_root()`
	@staticmethod
	def __is_v3_root(owner: Path) -> bool:
		s = owner / 'ꘖ/Ⰿ/♕/.v3-layout.json'
		return s.is_file() and (not any((x.is_symlink() or (hasattr(x, 'is_junction') and x.is_junction()) for x in (owner / 'ꘖ', owner / 'ꘖ/Ⰿ', owner / 'ꘖ/Ⰿ/♕', s))))
	# @used-by :meth:`RepoOwnerResolver.__resolve_anchor_owner()`
	@classmethod
	def __lookup_loaded_reverse_map(cls, bound_slice: list[Path], anchor: Path) -> Path | None:
		mod = sys.modules.get('Df.Harness.lib.path_state')
		rev_map = getattr(mod, 'OVERLAY_REVERSE_MAP', None) if None is not mod else None
		return cls.__match_reverse_map(rev_map, bound_slice, anchor) if rev_map else None
	# @used-by :meth:`RepoOwnerResolver.__lookup_loaded_reverse_map()`
	# @used-by :meth:`RepoOwnerResolver.__resolve_with_registry()`
	@classmethod
	def __match_reverse_map(cls, rev_map: dict, bound_slice: list[Path], anchor: Path) -> Path | None:
		from Df.Harness.lib.path_template import dfh_path_key
		r: Path | None = None
		for anc in bound_slice:
			hit = rev_map.get(dfh_path_key(anc))
			if None is not hit and hit.is_dir() and cls.__is_temp_compatible(anchor, hit):
				r = hit.resolve()
				break
		return r
	# @used-by :meth:`RepoOwnerResolver.__commondir_main_repo()`
	# @used-by :meth:`RepoOwnerResolver.__parse_gitdir_target()`
	@classmethod
	def __normalize_git_path(cls, raw: str) -> Path:
		norm = HostPathNormalizer(raw).normalize()
		if 'nt' == os.name and (not norm.drive):
			m = cls.__MSYS_DRIVE_RE.match(raw.replace('\\', '/'))
			if None is not m:
				norm = Path(f'{m.group(1).upper()}:/{m.group(2)}')
		return norm
	# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
	# @used-by :meth:`RepoOwnerResolver.__walk_owner_ancestors()`
	@classmethod
	def __owner_at_ancestor(cls, anc: Path) -> Path | None:
		if (anc / 'ꘖ').is_dir():
			r: Path | None = anc.parent if '_' == anc.name and 0 < len(anc.parents) else anc
		elif cls.is_dual_repo_root(anc):
			r = anc
		elif 4 <= len(anc.parts) and anc.parts[-4:] in cls.__V2_TAIL_SEGS:
			r = anc.parents[3]
		elif anc.name in ('code', '_') and cls.is_dual_repo_root(anc.parent):
			r = anc.parent
		else:
			r = None
		return r
	# @used-by :meth:`RepoOwnerResolver.gitdir_main_repo()`
	@classmethod
	def __parse_gitdir_target(cls, worktree_root: Path, raw: str) -> Path | None:
		lines = raw.splitlines()
		first = lines[0].strip() if lines else ''
		r: Path | None = None
		if first.lower().startswith('gitdir:'):
			norm = cls.__normalize_git_path(first.split(':', 1)[1].strip())
			gdir = norm.resolve() if norm.is_absolute() else (worktree_root / norm).resolve()
			if 3 <= len(gdir.parents) and 'worktrees' == gdir.parent.name and '.git' == gdir.parents[1].name:
				r = gdir.parents[2].resolve()
			else:
				r = cls.__commondir_main_repo(gdir)
		return r
	# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
	# @used-by :meth:`RepoOwnerResolver.resolve_repo_owner()`
	@classmethod
	def __resolve_anchor_owner(cls, anchor: Path, *, allow_registry_scan: bool, standalone_fallback: bool=True) -> Path | None:
		ancestors = cls.__temp_bounded_ancestors(anchor)
		if allow_registry_scan:
			r = cls.__resolve_with_registry(anchor, ancestors)
		else:
			local_idx, local_hit = cls.__walk_owner_ancestors(ancestors)
			bound = ancestors if None is local_idx else ancestors[:local_idx + 1]
			r = cls.__lookup_loaded_reverse_map(bound, anchor) or local_hit
		if None is r and standalone_fallback and (anchor / '.git').exists():
			r = anchor
		return r
	# @used-by :meth:`RepoOwnerResolver.__resolve_anchor_owner()`
	@classmethod
	def __resolve_with_registry(cls, anchor: Path, ancestors: list[Path]) -> Path | None:
		from Df.Harness.lib.path_resolve import dfh_load_registry
		from Df.Harness.lib.path_template import dfh_path_key
		r: Path | None = None
		try:
			reg = dfh_load_registry()
			if dfh_path_key(anchor) in reg.workspace_overrides:
				r = anchor
			else:
				bounded = cls.__trim_at_workspace_override(anchor, ancestors, reg.workspace_overrides)
				local_idx, local_hit = cls.__walk_owner_ancestors(bounded)
				bound = bounded if None is local_idx else bounded[:local_idx + 1]
				rev_map = cls.__fetch_registry_reverse_map(anchor, local_idx, local_hit, reg)
				r = cls.__match_reverse_map(rev_map, bound, anchor) or local_hit
		except (OSError, ValueError):
			_, r = cls.__walk_owner_ancestors(ancestors)
		return r
	# @used-by :meth:`RepoOwnerResolver.__resolve_anchor_owner()`
	# @used-by :meth:`RepoOwnerResolver.__worktree_dir_owner()`
	# @used-by :meth:`RepoOwnerResolver.gitdir_main_repo()`
	@classmethod
	def __temp_bounded_ancestors(cls, anchor: Path) -> list[Path]:
		in_tmp = cls.is_in_tempdir(anchor)
		tmp_root = Path(tempfile.gettempdir()).resolve() if in_tmp else None
		out: list[Path] = []
		for anc in (anchor, *anchor.parents):
			if None is not tmp_root and (anc == tmp_root or (not anc.is_relative_to(tmp_root))):
				break
			out.append(anc)
		return out
	# @used-by :meth:`RepoOwnerResolver.__resolve_with_registry()`
	@staticmethod
	def __trim_at_workspace_override(anchor: Path, ancestors: list[Path], overrides: dict) -> list[Path]:
		from Df.Harness.lib.path_template import dfh_path_key
		out: list[Path] = []
		for anc in ancestors:
			if anc != anchor and dfh_path_key(anc) in overrides:
				break
			out.append(anc)
		return out
	# @used-by :meth:`RepoOwnerResolver.__resolve_anchor_owner()`
	# @used-by :meth:`RepoOwnerResolver.__resolve_with_registry()`
	@classmethod
	def __walk_owner_ancestors(cls, ancestors: list[Path]) -> tuple[int | None, Path | None]:
		r: tuple[int | None, Path | None] = (None, None)
		for idx, anc in enumerate(ancestors):
			if 'ꘖ' == anc.name:
				continue
			hit = cls.__owner_at_ancestor(anc)
			if None is not hit:
				r = (idx, hit.resolve())
				break
		return r
	# @used-by :meth:`RepoOwnerResolver.resolve_repo_owner()`
	@classmethod
	def __worktree_dir_owner(cls, res: Path) -> Path | None:
		r: Path | None = None
		for anc in cls.__temp_bounded_ancestors(res):
			# 2027-01-02
			# "Resolve V3 worktree owners and arch-reviews index paths in RepoOwnerResolver (Slice S3)":
			# https://github.com/dmitry-ai/harness/issues/1669
			if 3 <= len(anc.parents) and 'worktrees' == anc.parent.name and anc.parents[1].name in ('data', '♺') and 'ꘖ' == anc.parents[2].name:
				r = anc.parents[4] if 4 <= len(anc.parents) and '_' == anc.parents[3].name else anc.parents[3]
				break
		return r
	# @used-by :meth:`Df.Harness.Arch.WorktreeAuditPolicy.WorktreeAuditPolicy.tracker_path()`
	# @used-by :meth:`RepoOwnerResolver.index_paths_for_root()`
	# @used-by tests/241–260/256.py::T256::t1
	@classmethod
	def arch_dir(cls, owner: Path | str) -> Path:
		res = Path(owner).resolve()
		# 2027-01-02
		# "Resolve V3 worktree owners and arch-reviews index paths in RepoOwnerResolver (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1669
		rel = 'ꘖ/Ⰿ/♕/arch-reviews' if cls.__is_v3_root(res) else ('_/ꘖ/data/arch-reviews' if cls.is_dual_repo_root(res) else 'ꘖ/data/arch-reviews')
		return res / rel
	# @used-by :meth:`Df.Harness.Gate.V3ContourStagedSpecification.V3ContourStagedSpecification.__is_nested_code_repo()`
	# @used-by :meth:`RepoOwnerResolver.resolve_repo_owner()`
	@classmethod
	def gitdir_main_repo(cls, repo: Path | str | None) -> Path | None:
		r: Path | None = None
		if None is not repo and str(repo).strip():
			for anc in cls.__temp_bounded_ancestors(Path(repo).resolve()):
				git_f = anc / '.git'
				if git_f.is_file():
					try:
						raw = git_f.read_text(encoding='utf-8', errors='replace')
					except OSError:
						raw = ''
					r = cls.__parse_gitdir_target(anc, raw)
					break
				if git_f.is_dir():
					break
		return r
	# @used-by :meth:`Df.Harness.Arch.DesignlessCodeDiffCapSpecification.DesignlessCodeDiffCapSpecification.__load_merged_index()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__with_overlay_owner_paths()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.arch_index_paths()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__pivot_index_paths()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__load_merged_index()`
	# @used-by tests/241–260/256.py::T256::t1
	@classmethod
	def index_paths_for_root(cls, root: Path | str) -> list[Path]:
		res = Path(root).resolve()
		primary = cls.arch_dir(res) / 'index.json'
		out = [primary]
		# 2027-01-02
		# "Resolve V3 worktree owners and arch-reviews index paths in RepoOwnerResolver (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1669
		if cls.__is_v3_root(res) and (leg := res / 'ꘖ/data/arch-reviews/index.json').is_file():
			out.append(leg)
		alt = res / ('ꘖ/data/arch-reviews/index.json' if cls.is_dual_repo_root(res) else '_/ꘖ/data/arch-reviews/index.json')
		if alt not in out and (res / '_').is_dir():
			out.append(alt)
		return out
	# @used-by :meth:`RepoOwnerResolver.__owner_at_ancestor()`
	# @used-by :meth:`RepoOwnerResolver.arch_dir()`
	# @used-by :meth:`RepoOwnerResolver.index_paths_for_root()`
	@staticmethod
	def is_dual_repo_root(owner: Path | str) -> bool:
		res = Path(owner).resolve()
		if (res / 'ꘖ').is_dir() and (not (res / '_/ꘖ').is_dir()):
			r = False
		else:
			r = (res / '_/ꘖ').is_dir() or ((res / '_').is_dir() and ((res / 'code').is_dir() or (res / '_/ꙮ').is_dir()))
		return r
	# @used-by :meth:`Df.Harness.Arch.DesignlessCodeDiffCapSpecification.DesignlessCodeDiffCapSpecification.__load_merged_index()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__can_walk_parent_db()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.is_arch_governed()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__collect_turn_index_paths()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__resolve_touched_owner()`
	# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__evidence_candidates()`
	# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.__root_evidence_dirs()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__is_temp_compatible()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__registered_discovery_owners()`
	# @used-by :meth:`Df.Harness.Completion.BlockedReportScopeSpecification.BlockedReportScopeSpecification.__pivot_index_paths()`
	# @used-by :meth:`Df.Harness.Gate.V3ContourStagedSpecification.V3ContourStagedSpecification.__matches_ancestor_code_repo()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__is_governed_workspace()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__load_merged_index()`
	# @used-by :meth:`Df.Harness.Issue.ChildCreatePolicySpecification.ChildCreatePolicySpecification.__select_unlinked_store()`
	# @used-by :meth:`Df.Harness.Issue.ParentRequirementSpecification.ParentRequirementSpecification.__can_walk_parent_db()`
	# @used-by :meth:`RepoOwnerResolver.__fetch_registry_reverse_map()`
	# @used-by :meth:`RepoOwnerResolver.__is_temp_compatible()`
	# @used-by :meth:`RepoOwnerResolver.__temp_bounded_ancestors()`
	@staticmethod
	def is_in_tempdir(path: Path | str) -> bool:
		try:
			r = Path(path).resolve().is_relative_to(Path(tempfile.gettempdir()).resolve())
		except (OSError, ValueError):
			r = False
		return r
	# 2026-12-14 "Implement ReviewStorageRouter and route ReviewStore to owning storage_root": https://github.com/dmitry-ai/harness/issues/722
	# @used-by :meth:`Df.Apps.Magento.Aspect.CoreFixModuleScopeCheck.CoreFixModuleScopeCheck.__resolve_owner_project()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.ForeignVendorPatchCheck.ForeignVendorPatchCheck.__resolve_owner_project()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.PhpTestHygieneCheck.PhpTestHygieneCheck.__find_magento_project()`
	# @used-by :meth:`Df.Apps.Magento.Aspect.VendorPatchHygieneCheck.VendorPatchHygieneCheck.__find_project_root()`
	# @used-by :meth:`Df.Harness.App.AppRegistry.AppRegistry.__resolve_repo_apps_and_root()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__with_overlay_owner_paths()`
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.arch_index_paths()`
	# @used-by :meth:`Df.Harness.Arch.Evaluator.Evaluator.__resolve_touched_owner()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.__workspace_related_owners()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.iter_candidate_storage_roots()`
	# @used-by :meth:`Df.Harness.Arch.ReviewStorageRouter.ReviewStorageRouter.resolve_storage_root()`
	# @used-by :meth:`Df.Harness.Arch.WorktreeAuditPolicy.WorktreeAuditPolicy.owning_project_root()`
	# @used-by :meth:`Df.Harness.Aspect.StageAdapter.StageAdapter.__live_policy_roots()`
	# @used-by :meth:`Df.Harness.Cli.GitShim.GitShim.__policy_root_env()`
	# @used-by :meth:`Df.Harness.Gate.EmergencyBypassRecorder.EmergencyBypassRecorder.__resolve_turns_dir()`
	# @used-by :meth:`Df.Harness.Gate.WorktreeIsolationGate.WorktreeIsolationGate.__collect_repo_turns()`
	# @used-by :meth:`Df.Harness.Git.LandTimeoutEscalationSpecification.LandTimeoutEscalationSpecification.__resolve_turn_cid()`
	# @used-by :meth:`Df.Harness.Receipt.HermeticFirewallPolicyGate.HermeticFirewallPolicyGate.__watch_paths()`
	# @used-by tests/241–260/256.py::T256::t1
	# @used-by tests/41–60/53.py
	@classmethod
	def resolve_repo_owner(cls, repo: Path | str | None, *, allow_registry_scan: bool=False, standalone_fallback: bool=True) -> Path | None:
		r: Path | None = None
		if None is not repo and str(repo).strip():
			res = Path(repo).resolve()
			main_repo = cls.gitdir_main_repo(res)
			if None is not main_repo:
				r = cls.__resolve_anchor_owner(main_repo, allow_registry_scan=allow_registry_scan, standalone_fallback=standalone_fallback) or cls.__worktree_dir_owner(res)
			else:
				r = cls.__worktree_dir_owner(res) or cls.__resolve_anchor_owner(res, allow_registry_scan=allow_registry_scan, standalone_fallback=standalone_fallback)
		return r
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.load_merged_index()`
	# @used-by tests/241–260/256.py::T256::t1
	@staticmethod
	def root_from_index_path(idx_path: Path | str) -> Path:
		idx_res = Path(idx_path).resolve()
		# 2027-01-02
		# "Resolve V3 worktree owners and arch-reviews index paths in RepoOwnerResolver (Slice S3)":
		# https://github.com/dmitry-ai/harness/issues/1669
		i = next((k for k, p in enumerate(idx_res.parents) if 'ꘖ' == p.name), -1)
		base = idx_res.parents[i + 1] if 0 <= i and i + 1 < len(idx_res.parents) else idx_res.parents[3]
		return base.parent if '_' == base.name and 1 <= len(base.parents) else base
