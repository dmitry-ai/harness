# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
from __future__ import annotations
from collections.abc import Iterable
from pathlib import Path, PurePosixPath
from typing import Any
import ast
import hashlib
import json
# 2026-12-14 "Implement RepoOwnerResolver for arbitrary-depth repository owner resolution": https://github.com/dmitry-ai/harness/issues/715
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
from Df.Harness.lib.code_size_ops import dfh_analyze_python_source
from agent_tools.research import json_data
from agent_tools.storage import locked, replace_bytes
from agent_tools.tdd.classifier import classify_code_path
class WorktreeAuditPolicy:
	# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
	MAX_THIN_REEXPORT_SLOC = 40
	MAX_WORKTREE_PROD_FILES = 8
	# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
	__HARNESS_PREFIX = ('scripts/Df/Apps/', 'scripts/Df/Harness/')
	__PLATFORM_NAMES = frozenset({'Antigravity', 'Codex', 'OpenCode'})
	__PLATFORM_PREFIX_PARTS = ('scripts', 'Df', 'Harness', 'Platform')
	__THIN_REEXPORT_PREFIX = 'scripts/agent_tools/'
	# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
	# 2026-12-25 "Open Df.Apps architecture boundaries and implement AppRegistry microkernel loader": https://github.com/dmitry-ai/harness/issues/913
	# @used-by :meth:`WorktreeAuditPolicy.__is_thin_reexport()`
	@staticmethod
	def __imported_harness_paths(tree: ast.AST) -> set[str]:
		paths: set[str] = set()
		for node in ast.walk(tree):
			if isinstance(node, ast.Import):
				for alias in node.names:
					if alias.name.startswith(('Df.Apps.', 'Df.Harness.')):
						base = f"scripts/{alias.name.replace('.', '/')}"
						paths.update((f'{base}.py', f'{base}/__init__.py'))
			elif isinstance(node, ast.ImportFrom) and 0 == node.level and node.module and (node.module in ('Df.Apps', 'Df.Harness') or node.module.startswith(('Df.Apps.', 'Df.Harness.'))):
				base = f"scripts/{node.module.replace('.', '/')}"
				paths.update((f'{base}.py', f'{base}/__init__.py'))
				for alias in node.names:
					if alias.name and '*' != alias.name:
						paths.update((f'{base}/{alias.name}.py', f'{base}/{alias.name}/__init__.py'))
		return paths
	# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
	# @used-by :meth:`WorktreeAuditPolicy.logical_unit_count()`
	@staticmethod
	def __is_thin_reexport(repo: Path, rel: str, harness_paths: set[str], overrides: dict[str, str]) -> bool:
		r = False
		if rel.startswith(WorktreeAuditPolicy.__THIN_REEXPORT_PREFIX) and rel.endswith('.py'):
			src = WorktreeAuditPolicy.__read_source(repo, rel, overrides)
			if None is not src:
				try:
					tree = ast.parse(src)
				except (SyntaxError, ValueError):
					tree = None
				if None is not tree and (not any((isinstance(n, ast.ClassDef) for n in ast.walk(tree)))):
					sloc = int(dfh_analyze_python_source(src).get('file_sloc') or 0)
					r = WorktreeAuditPolicy.MAX_THIN_REEXPORT_SLOC >= sloc and bool(WorktreeAuditPolicy.__imported_harness_paths(tree) & harness_paths)
		return r
	# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
	# @used-by :meth:`WorktreeAuditPolicy.logical_unit_count()`
	@staticmethod
	def __logical_unit_key(rel: str) -> str:
		parts = PurePosixPath(rel).parts
		if 6 <= len(parts) and WorktreeAuditPolicy.__PLATFORM_PREFIX_PARTS == parts[:4] and parts[4] in WorktreeAuditPolicy.__PLATFORM_NAMES and rel.endswith('.py'):
			r = f"platform_adapter:{'/'.join(parts[5:])}"
		else:
			r = rel
		return r
	# @used-by :meth:`WorktreeAuditPolicy.allows_pre_tool_worktree_edit()`
	# @used-by :meth:`WorktreeAuditPolicy.load_tracked_files()`
	# @used-by :meth:`WorktreeAuditPolicy.logical_unit_count()`
	# @used-by :meth:`WorktreeAuditPolicy.record_allowed_worktree_edit()`
	@staticmethod
	def __norm_rel(rel: str) -> str:
		return str(rel or '').strip().replace('\\', '/').lstrip('./')
	# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
	# @used-by :meth:`WorktreeAuditPolicy.__is_thin_reexport()`
	@staticmethod
	def __read_source(repo: Path, rel: str, overrides: dict[str, str]) -> str | None:
		if rel in overrides:
			r: str | None = overrides[rel]
		else:
			path = Path(repo) / rel
			try:
				r = path.read_text(encoding='utf-8') if path.is_file() else None
			except (OSError, UnicodeError):
				r = None
		return r
	# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_with_design_or_worktree()`
	@staticmethod
	def allows_pre_tool_worktree_edit(repo: Path | None, rel: str, *, max_files: int=MAX_WORKTREE_PROD_FILES, new_text: str | None=None) -> tuple[bool, int]:
		if not WorktreeAuditPolicy.is_linked_worktree(repo):
			r = (False, 0)
		else:
			res = Path(repo)
			tracked = WorktreeAuditPolicy.load_tracked_files(res)
			norm = WorktreeAuditPolicy.__norm_rel(rel)
			projected = tracked | ({norm} if norm else set())
			overrides = {norm: new_text} if norm and None is not new_text else None
			count = WorktreeAuditPolicy.logical_unit_count(res, projected, content_overrides=overrides)
			r = (max_files >= count, count)
		return r
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_with_design_or_worktree()`
	# @used-by :meth:`Df.Harness.Arch.IssueSpecHydrator.IssueSpecHydrator.requires_design_spec()`
	# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.apply_needs_changes_divergence()`
	# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.capture_prepare_base_sha()`
	# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.resolve_repo_shas()`
	# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.reset_worktree()`
	# @used-by :meth:`WorktreeAuditPolicy.allows_pre_tool_worktree_edit()`
	# @used-by :meth:`WorktreeAuditPolicy.record_allowed_worktree_edit()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
	@staticmethod
	def is_linked_worktree(repo: Path | None) -> bool:
		return None is not repo and (Path(repo).resolve() / '.git').is_file()
	# @used-by :meth:`WorktreeAuditPolicy.allows_pre_tool_worktree_edit()`
	# @used-by :meth:`WorktreeAuditPolicy.record_allowed_worktree_edit()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_03_worktree_pivot_resetter_rolls_back_intermediate_commits_and_clears_tracker()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02b_worktree_policy_never_shadows_design_and_tracks_post_allow()`
	@staticmethod
	def load_tracked_files(repo: Path) -> set[str]:
		tpath = WorktreeAuditPolicy.tracker_path(repo)
		out: set[str] = set()
		if tpath.is_file():
			try:
				data = json.loads(tpath.read_text(encoding='utf-8'))
			except (OSError, ValueError):
				data = None
			if isinstance(data, dict):
				out = {WorktreeAuditPolicy.__norm_rel(x) for x in (data.get('files') or ()) if WorktreeAuditPolicy.__norm_rel(x)}
		return out
	# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
	# @used-by :meth:`WorktreeAuditPolicy.allows_pre_tool_worktree_edit()`
	# @used-by :meth:`WorktreeAuditPolicy.record_allowed_worktree_edit()`
	# @used-by :meth:`test_app_registry_and_boundaries.AppRegistryAndBoundariesTests.test_03_arch_tier0_gates_govern_df_apps_single_class_worktree_and_genealogy()`
	# @used-by :meth:`test_worktree_logical_budget.WorktreeLogicalBudgetTests.test_01_thin_agent_tools_reexports_weight_zero_only_when_paired_and_bounded()`
	# @used-by :meth:`test_worktree_logical_budget.WorktreeLogicalBudgetTests.test_02_symmetric_platform_adapters_collapse_to_one_logical_unit()`
	# @used-by :meth:`test_worktree_logical_budget.WorktreeLogicalBudgetTests.test_04_pre_disk_write_record_and_malformed_sources_fail_closed()`
	@staticmethod
	def logical_unit_count(repo: Path, rels: Iterable[str], *, content_overrides: dict[str, str] | None=None) -> int:
		norm_rels = {n for raw in rels if (n := WorktreeAuditPolicy.__norm_rel(raw))}
		overrides = {WorktreeAuditPolicy.__norm_rel(k): v for k, v in (content_overrides or {}).items() if WorktreeAuditPolicy.__norm_rel(k)}
		harness_paths = {p for p in norm_rels if p.startswith(WorktreeAuditPolicy.__HARNESS_PREFIX)}
		units = {WorktreeAuditPolicy.__logical_unit_key(p) for p in norm_rels if not (harness_paths and WorktreeAuditPolicy.__is_thin_reexport(repo, p, harness_paths, overrides))}
		return len(units)
	# 2026-12-14 "Implement RepoOwnerResolver for arbitrary-depth repository owner resolution": https://github.com/dmitry-ai/harness/issues/715
	# @used-by :meth:`WorktreeAuditPolicy.tracker_path()`
	# @used-by :meth:`test_repo_owner_resolver.RepoOwnerResolverTests.test_05_enforcement_worktree_policy_fresh_dual_repo_and_hotpath_budget()`
	@staticmethod
	def owning_project_root(repo: Path | None) -> Path | None:
		if None is repo:
			r: Path | None = None
		else:
			res = Path(repo).resolve()
			r = RepoOwnerResolver.resolve_repo_owner(res) or res.parent
		return r
	# @used-by :meth:`Df.Harness.Aspect.Observers.PreToolReceiptObserver.PreToolReceiptObserver.__record_worktree_edit()`
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__record_worktree_edit()`
	# @used-by :meth:`test_arch_clean_slate_cegar_pivot.ArchCleanSlateCegarPivotReplayTests.test_01_replay_778_r1_to_r15_divergence_rollback_supersession_and_boundary_ruling()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_03_worktree_pivot_resetter_rolls_back_intermediate_commits_and_clears_tracker()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
	# @used-by :meth:`test_repo_owner_resolver.RepoOwnerResolverTests.test_05_enforcement_worktree_policy_fresh_dual_repo_and_hotpath_budget()`
	# @used-by :meth:`test_worktree_logical_budget.WorktreeLogicalBudgetTests.test_03_enforcement_passes_proposed_new_text_and_cites_consumer_first()`
	# @used-by :meth:`test_worktree_logical_budget.WorktreeLogicalBudgetTests.test_04_pre_disk_write_record_and_malformed_sources_fail_closed()`
	@staticmethod
	def record_allowed_worktree_edit(repo: Path | None, rel: str, *, new_text: str | None=None) -> dict[str, Any] | None:
		norm = WorktreeAuditPolicy.__norm_rel(rel)
		r: dict[str, Any] | None = None
		if norm and WorktreeAuditPolicy.is_linked_worktree(repo) and 'production' == classify_code_path(Path(norm)):
			res = Path(repo).resolve()
			tpath = WorktreeAuditPolicy.tracker_path(res)
			tpath.parent.mkdir(parents=True, exist_ok=True)
			with locked(tpath.with_suffix('.lock')):
				cur = WorktreeAuditPolicy.load_tracked_files(res)
				cur.add(norm)
				# 2026-12-14 "Count logical production units in WorktreeAuditPolicy and document Consumer-First": https://github.com/dmitry-ai/harness/issues/732
				overrides = {norm: new_text} if None is not new_text else None
				payload = {'worktree': res.as_posix(), 'files': sorted(cur), 'count': len(cur), 'logical_count': WorktreeAuditPolicy.logical_unit_count(res, cur, content_overrides=overrides)}
				replace_bytes(tpath, json_data(payload))
				r = payload
		return r
	# 2026-12-14 "Implement RepoOwnerResolver for arbitrary-depth repository owner resolution": https://github.com/dmitry-ai/harness/issues/715
	# @used-by :meth:`Df.Harness.Arch.WorktreePivotResetter.WorktreePivotResetter.__clear_worktree_tracker()`
	# @used-by :meth:`WorktreeAuditPolicy.load_tracked_files()`
	# @used-by :meth:`WorktreeAuditPolicy.record_allowed_worktree_edit()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
	# @used-by :meth:`test_repo_owner_resolver.RepoOwnerResolverTests.test_05_enforcement_worktree_policy_fresh_dual_repo_and_hotpath_budget()`
	# @used-by :meth:`test_worktree_logical_budget.WorktreeLogicalBudgetTests.test_04_pre_disk_write_record_and_malformed_sources_fail_closed()`
	@staticmethod
	def tracker_path(repo: Path) -> Path:
		res = Path(repo).resolve()
		owner = WorktreeAuditPolicy.owning_project_root(res) or res.parent
		wt_sha = hashlib.sha256(res.as_posix().casefold().encode('utf-8')).hexdigest()[:16]
		return RepoOwnerResolver.arch_dir(owner) / 'worktree-edits' / f'{wt_sha}.json'
