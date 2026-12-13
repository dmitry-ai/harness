# 2026-12-08 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-08 "Implement worktree single-pass audit, factual claim verifier, and ADR precedent store": https://github.com/dmitry-ai/harness/issues/613
from __future__ import annotations
from pathlib import Path
from typing import Any
import hashlib
import json
# 2026-12-14 "Implement RepoOwnerResolver for arbitrary-depth repository owner resolution": https://github.com/dmitry-ai/harness/issues/715
from Df.Harness.Arch.RepoOwnerResolver import RepoOwnerResolver
from agent_tools.research import json_data
from agent_tools.storage import locked, replace_bytes
from agent_tools.tdd.classifier import classify_code_path
class WorktreeAuditPolicy:
	MAX_WORKTREE_PROD_FILES = 8
	# @used-by :meth:`WorktreeAuditPolicy.allows_pre_tool_worktree_edit()`
	# @used-by :meth:`WorktreeAuditPolicy.load_tracked_files()`
	# @used-by :meth:`WorktreeAuditPolicy.record_allowed_worktree_edit()`
	@staticmethod
	def __norm_rel(rel: str) -> str:
		return str(rel or '').strip().replace('\\', '/').lstrip('./')
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_with_design_or_worktree()`
	@staticmethod
	def allows_pre_tool_worktree_edit(repo: Path | None, rel: str, *, max_files: int=MAX_WORKTREE_PROD_FILES) -> tuple[bool, int]:
		if not WorktreeAuditPolicy.is_linked_worktree(repo):
			r = (False, 0)
		else:
			tracked = WorktreeAuditPolicy.load_tracked_files(Path(repo))
			norm = WorktreeAuditPolicy.__norm_rel(rel)
			projected = tracked | ({norm} if norm else set())
			r = (max_files >= len(projected), len(projected))
		return r
	# @used-by :meth:`Df.Harness.Arch.Enforcement.Enforcement.__evaluate_write_with_design_or_worktree()`
	# @used-by :meth:`WorktreeAuditPolicy.allows_pre_tool_worktree_edit()`
	# @used-by :meth:`WorktreeAuditPolicy.record_allowed_worktree_edit()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
	@staticmethod
	def is_linked_worktree(repo: Path | None) -> bool:
		return None is not repo and (Path(repo).resolve() / '.git').is_file()
	# @used-by :meth:`WorktreeAuditPolicy.allows_pre_tool_worktree_edit()`
	# @used-by :meth:`WorktreeAuditPolicy.record_allowed_worktree_edit()`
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
	# @used-by :meth:`Df.Harness.Gate.PreToolRegistry.PreToolRegistry.__record_worktree_edit()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
	# @used-by :meth:`test_repo_owner_resolver.RepoOwnerResolverTests.test_05_enforcement_worktree_policy_fresh_dual_repo_and_hotpath_budget()`
	@staticmethod
	def record_allowed_worktree_edit(repo: Path | None, rel: str) -> dict[str, Any] | None:
		norm = WorktreeAuditPolicy.__norm_rel(rel)
		r: dict[str, Any] | None = None
		if norm and WorktreeAuditPolicy.is_linked_worktree(repo) and 'production' == classify_code_path(Path(norm)):
			res = Path(repo).resolve()
			tpath = WorktreeAuditPolicy.tracker_path(res)
			tpath.parent.mkdir(parents=True, exist_ok=True)
			with locked(tpath.with_suffix('.lock')):
				cur = WorktreeAuditPolicy.load_tracked_files(res)
				cur.add(norm)
				payload = {'worktree': res.as_posix(), 'files': sorted(cur), 'count': len(cur)}
				replace_bytes(tpath, json_data(payload))
				r = payload
		return r
	# 2026-12-14 "Implement RepoOwnerResolver for arbitrary-depth repository owner resolution": https://github.com/dmitry-ai/harness/issues/715
	# @used-by :meth:`WorktreeAuditPolicy.load_tracked_files()`
	# @used-by :meth:`WorktreeAuditPolicy.record_allowed_worktree_edit()`
	# @used-by :meth:`test_arch_worktree_claims_and_adr_precedents.ArchWorktreeClaimsAndAdrPrecedentsTests.test_02a_worktree_policy_cap_and_staged_commit_guard()`
	# @used-by :meth:`test_repo_owner_resolver.RepoOwnerResolverTests.test_05_enforcement_worktree_policy_fresh_dual_repo_and_hotpath_budget()`
	@staticmethod
	def tracker_path(repo: Path) -> Path:
		res = Path(repo).resolve()
		owner = WorktreeAuditPolicy.owning_project_root(res) or res.parent
		wt_sha = hashlib.sha256(res.as_posix().casefold().encode('utf-8')).hexdigest()[:16]
		return RepoOwnerResolver.arch_dir(owner) / 'worktree-edits' / f'{wt_sha}.json'
