# 2026-12-22 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-22 "Implement sterile strategic pivot packaging and atomic worktree rollback": https://github.com/dmitry-ai/harness/issues/826
from __future__ import annotations
from pathlib import Path
from typing import Any
import re
import subprocess
from Df.Harness.Arch.ReviewIndexRepository import ReviewIndexRepository
from Df.Harness.Arch.WorktreeAuditPolicy import WorktreeAuditPolicy
from Df.Harness.lib.path_template import dfh_is_linked
from agent_tools.path_registry import project_paths
from agent_tools.research import inside, json_data
from agent_tools.storage import locked, replace_bytes, write_immutable_bytes
from agent_tools.tdd.classifier import classify_code_path
_NO_WINDOW = getattr(subprocess, 'CREATE_NO_WINDOW', 0)
class WorktreePivotResetter:
	__SAFE_ID_RE = re.compile(r'[^A-Za-z0-9._-]+')
	# @used-by :meth:`WorktreePivotResetter.reset_worktree()`
	@staticmethod
	def __archive_and_reset(storage_root: Path, repo_p: Path, resolved_base: str, untracked: list[str], pivot_id: str) -> str:
		safe_id = WorktreePivotResetter.__SAFE_ID_RE.sub('-', str(pivot_id or 'pivot').strip()).strip('-') or 'pivot'
		root_p = project_paths(storage_root, exact_root=True).root.resolve()
		patch_p = ReviewIndexRepository.arch_dir(storage_root) / 'pivots' / f'archive-{safe_id}.patch'
		write_immutable_bytes(patch_p, WorktreePivotResetter.__build_archive_patch(repo_p, resolved_base, untracked), diff_error='Immutable pivot archive patch differs')
		WorktreePivotResetter.__git_run(repo_p, 'reset', '--hard', resolved_base)
		for rel in untracked:
			fp = inside(repo_p, rel)
			if fp.is_file() and (not dfh_is_linked(fp)):
				fp.unlink()
		WorktreePivotResetter.__clear_worktree_tracker(repo_p)
		return patch_p.resolve().relative_to(root_p).as_posix() if patch_p.resolve().is_relative_to(root_p) else patch_p.as_posix()
	# @used-by :meth:`WorktreePivotResetter.__archive_and_reset()`
	@staticmethod
	def __build_archive_patch(repo_p: Path, base_sha: str, untracked_code: list[str]) -> bytes:
		tracked_diff = WorktreePivotResetter.__git_run(repo_p, 'diff', base_sha)
		parts: list[str] = [tracked_diff] if tracked_diff else []
		for rel in untracked_code:
			fp = inside(repo_p, rel)
			if fp.is_file() and (not dfh_is_linked(fp)):
				body = fp.read_text(encoding='utf-8', errors='replace')
				lines = ''.join((f'+{ln}\n' for ln in body.splitlines()))
				parts.append(f'--- /dev/null\n+++ b/{rel}\n@@ -0,0 +1,{len(body.splitlines())} @@\n{lines}')
		return ('\n'.join(parts) + '\n').encode('utf-8')
	# @used-by :meth:`WorktreePivotResetter.__archive_and_reset()`
	@staticmethod
	def __clear_worktree_tracker(repo_p: Path) -> None:
		tpath = WorktreeAuditPolicy.tracker_path(repo_p)
		tpath.parent.mkdir(parents=True, exist_ok=True)
		with locked(tpath.with_suffix('.lock')):
			replace_bytes(tpath, json_data({'worktree': repo_p.as_posix(), 'files': [], 'count': 0, 'logical_count': 0}))
	# @used-by :meth:`WorktreePivotResetter.reset_worktree()`
	@staticmethod
	def __collect_untracked_code(repo_p: Path) -> list[str]:
		raw = WorktreePivotResetter.__git_run(repo_p, 'ls-files', '--others', '--exclude-standard')
		out: list[str] = []
		for ln in raw.splitlines():
			rel = ln.strip().replace('\\', '/').lstrip('./')
			if rel and (not WorktreePivotResetter.__is_protected_path(rel)) and classify_code_path(Path(rel)) in ('production', 'test'):
				out.append(rel)
		return sorted(set(out))
	# @used-by :meth:`WorktreePivotResetter.__archive_and_reset()`
	# @used-by :meth:`WorktreePivotResetter.__build_archive_patch()`
	# @used-by :meth:`WorktreePivotResetter.__collect_untracked_code()`
	# @used-by :meth:`WorktreePivotResetter.merge_base_sha()`
	# @used-by :meth:`WorktreePivotResetter.reset_worktree()`
	@staticmethod
	def __git_run(repo_p: Path, *args: str, check: bool=True) -> str:
		cp = subprocess.run(['git', '--no-optional-locks', '-C', str(repo_p), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=30, check=False, creationflags=_NO_WINDOW)
		if check and 0 != cp.returncode:
			raise ValueError(f"git {' '.join(args)} failed in {repo_p}: {(cp.stderr or cp.stdout).strip()}")
		return cp.stdout if 0 == cp.returncode else ''
	# @used-by :meth:`WorktreePivotResetter.__collect_untracked_code()`
	@staticmethod
	def __is_protected_path(rel: str) -> bool:
		norm = rel.strip().replace('\\', '/').lstrip('./')
		return norm.startswith(('\ua616/', '_/\ua616/', '.git/')) or '/\ua616/' in f'/{norm}'
	# @used-by :meth:`Df.Harness.Arch.PivotDivergenceSpecification.PivotDivergenceSpecification.resolve_repo_shas()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotPackager.StrategicPivotPackager.prepare_pivot()`
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__maybe_reset_worktree()`
	@staticmethod
	def merge_base_sha(repo: Path | None, *, target_branch: str='main') -> str | None:
		r: str | None = None
		if None is not repo and (Path(repo).resolve() / '.git').exists():
			repo_p = Path(repo).resolve()
			mb = WorktreePivotResetter.__git_run(repo_p, 'merge-base', target_branch, 'HEAD', check=False).strip()
			r = mb if mb else (WorktreePivotResetter.__git_run(repo_p, 'rev-parse', 'HEAD', check=False).strip() or None)
		return r
	# @used-by :meth:`Df.Harness.Arch.StrategicPivotStore.StrategicPivotStore.__maybe_reset_worktree()`
	# @used-by :meth:`test_arch_strategic_pivot_store_and_reset.ArchStrategicPivotStoreAndResetTests.test_03_worktree_pivot_resetter_rolls_back_intermediate_commits_and_clears_tracker()`
	@staticmethod
	def reset_worktree(storage_root: Path, repo: Path, *, base_commit_sha: str, pivot_id: str) -> dict[str, Any]:
		raw_repo = Path(repo)
		if dfh_is_linked(raw_repo) or (not WorktreeAuditPolicy.is_linked_worktree(raw_repo)):
			raise ValueError(f'WorktreePivotResetter refuses main or non-linked repository: {repo}; run inside an isolated linked worktree')
		repo_p = raw_repo.resolve()
		resolved_base = WorktreePivotResetter.__git_run(repo_p, 'rev-parse', '--verify', f'{base_commit_sha}^{{commit}}').strip()
		tracked = sorted({ln.strip().replace('\\', '/').lstrip('./') for ln in WorktreePivotResetter.__git_run(repo_p, 'diff', '--name-only', resolved_base).splitlines() if ln.strip()})
		untracked = WorktreePivotResetter.__collect_untracked_code(repo_p)
		rel_patch = WorktreePivotResetter.__archive_and_reset(storage_root, repo_p, resolved_base, untracked, pivot_id)
		removed = sorted({rel for rel in (*tracked, *untracked) if not (repo_p / rel).exists()})
		reset = sorted({rel for rel in tracked if (repo_p / rel).exists()})
		return {'archive_patch': rel_patch, 'base_commit_sha': resolved_base, 'removed_modules': removed, 'reset_modules': reset, 'worktree': repo_p.as_posix()}
