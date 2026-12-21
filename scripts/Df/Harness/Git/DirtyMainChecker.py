# 2026-11-26 Dmitrii Fediuk https://github.com/dmitrii-fediuk
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
from Df.Harness.Git.RepoGate import RepoGate
# 2026-11-26 "Move repository and grounding subsystems into Df/Harness single-class modules": https://github.com/dmitry-ai/harness/issues/382
class DirtyMainChecker:
	# 2026-12-16 "Exempt non-overlapping V2 meta-runtime paths in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/761
	__META_RUNTIME_PARTS = frozenset({'\ua616', '\ua66e', '\U0001f56e'})
	# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
	# @used-by :func:`agent_tools.polyglot_land.dirty_blocking_main_files()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__merge_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__phase2_commit()`
	# @used-by :meth:`test_batch_worktree_lander.BatchWorktreeLanderTests.test_03_cli_multi_worktree_dispatch_legacy_namespace_and_dirty_main_multi_branch()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_landing_lease_and_polyglot_land()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_worktree_helper_branches_audit_and_tags()`
	# @used-by :meth:`test_dirty_main_meta_runtime.DirtyMainMetaRuntimeTests.test_non_overlapping_v2_meta_runtime_paths_do_not_block_while_overlapping_paths_do()`
	# @used-by :meth:`test_dirty_main_meta_runtime.DirtyMainMetaRuntimeTests.test_untracked_meta_subdir_overlap_and_rename_source_block()`
	def __init__(self, main_repo: Path, branch: str | Sequence[str]) -> None:
		self.__main_repo = main_repo
		self.__branches = (branch,) if isinstance(branch, str) else tuple(branch)
	# 2026-12-16 "Exempt non-overlapping V2 meta-runtime paths in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/761
	# 2026-12-21 "Implement CommentDiff-aware BatchWorktreeLander for parallel DAG worktrees": https://github.com/dmitry-ai/harness/issues/799
	# @used-by :meth:`DirtyMainChecker.find_blocking()`
	def __branch_touched(self) -> set[str]:
		touched: set[str] = set()
		gate = RepoGate(self.__main_repo)
		for br in self.__branches:
			proc = gate.run_read(['diff', '--name-only', '-z', f'HEAD..{br}'], check=False)
			raw = proc.stdout.decode('utf-8', errors='replace') if 0 == proc.returncode else ''
			touched.update((ln.replace('\\', '/').removeprefix('./').casefold() for ln in raw.split('\x00') if ln))
		return touched
	# 2026-12-16 "Exempt non-overlapping V2 meta-runtime paths in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/761
	# @used-by :meth:`DirtyMainChecker.find_blocking()`
	@staticmethod
	def __is_meta_runtime_path(rel_posix: str) -> bool:
		return any((part in DirtyMainChecker.__META_RUNTIME_PARTS for part in rel_posix.replace('\\', '/').split('/') if part and '.' != part))
	# 2026-12-16 "Exempt non-overlapping V2 meta-runtime paths in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/761
	# @used-by :meth:`DirtyMainChecker.find_blocking()`
	@staticmethod
	def __porcelain_paths(raw: str) -> list[str]:
		entries = [e for e in (raw or '').split('\x00') if e]
		paths: list[str] = []
		idx = 0
		while idx < len(entries):
			entry = entries[idx]
			cur = entry[3:].replace('\\', '/').removeprefix('./')
			if cur:
				paths.append(cur)
			if any((c in ('R', 'C') for c in entry[:2])) and idx + 1 < len(entries):
				orig = entries[idx + 1].replace('\\', '/').removeprefix('./')
				if orig:
					paths.append(orig)
				idx += 2
			else:
				idx += 1
		return paths
	# 2026-12-16 "Exempt non-overlapping V2 meta-runtime paths in DirtyMainChecker": https://github.com/dmitry-ai/harness/issues/761
	# @used-by :func:`agent_tools.polyglot_land.dirty_blocking_main_files()`
	# @used-by :meth:`Df.Harness.Git.BatchWorktreeLander.BatchWorktreeLander.__merge_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__land_under_lease()`
	# @used-by :meth:`Df.Harness.Git.WorktreeLander.WorktreeLander.__phase2_commit()`
	# @used-by :meth:`test_batch_worktree_lander.BatchWorktreeLanderTests.test_03_cli_multi_worktree_dispatch_legacy_namespace_and_dirty_main_multi_branch()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_landing_lease_and_polyglot_land()`
	# @used-by :meth:`test_df_harness_s11_wave2c_git.DfHarnessS11Wave2CGitTests.test_worktree_helper_branches_audit_and_tags()`
	# @used-by :meth:`test_dirty_main_meta_runtime.DirtyMainMetaRuntimeTests.test_non_overlapping_v2_meta_runtime_paths_do_not_block_while_overlapping_paths_do()`
	# @used-by :meth:`test_dirty_main_meta_runtime.DirtyMainMetaRuntimeTests.test_untracked_meta_subdir_overlap_and_rename_source_block()`
	def find_blocking(self) -> list[str]:
		from agent_tools.addon_observability import is_live_runtime_data_file
		raw = RepoGate(self.__main_repo).git('status', '--porcelain', '-z', '--untracked-files=all').decode('utf-8', errors='replace')
		dirty = self.__porcelain_paths(raw)
		if not dirty:
			r: list[str] = []
		else:
			touched = self.__branch_touched()
			r = [rel for rel in dirty if rel.casefold() in touched or ((not is_live_runtime_data_file(self.__main_repo, rel)) and (not self.__is_meta_runtime_path(rel)))]
		return r
