# 2026-12-21 Dmitrii Fediuk https://github.com/dmitrii-fediuk
# 2026-12-21 "Implement SHA-256 COMPACT-1 verification and live active_worktrees diagnostics": https://github.com/dmitry-ai/harness/issues/806
from __future__ import annotations
from collections.abc import Sequence
from pathlib import Path
class ActiveWorktreeLocator:
	# @used-by :meth:`ActiveWorktreeLocator.list_active_worktrees()`
	@staticmethod
	def __find_worktrees_dirs(base: Path) -> list[Path]:
		out: list[Path] = []
		seen: set[str] = set()
		for depth, anc in enumerate((base, *base.parents)):
			if 6 < depth:
				break
			for rel in ('\ua616/data/worktrees', '_/\ua616/data/worktrees'):
				cand = anc / rel
				if cand.is_dir():
					key = cand.resolve().as_posix().lower()
					if key not in seen:
						seen.add(key)
						out.append(cand.resolve())
			if out:
				break
		return out
	# @used-by :meth:`ActiveWorktreeLocator.__read_worktree_entry()`
	@staticmethod
	def __read_head_branch(gitdir: Path) -> str:
		try:
			raw = (gitdir / 'HEAD').read_text(encoding='utf-8', errors='replace').strip()
		except OSError:
			raw = ''
		return raw[16:].strip() if raw.startswith('ref: refs/heads/') else (raw[5:].strip() if raw.startswith('ref: ') else raw[:12])
	# @used-by :meth:`ActiveWorktreeLocator.list_active_worktrees()`
	@staticmethod
	def __read_worktree_entry(entry: Path) -> dict[str, str] | None:
		r: dict[str, str] | None = None
		dot_git = entry / '.git'
		if entry.is_dir() and dot_git.is_file():
			try:
				first = (dot_git.read_text(encoding='utf-8', errors='replace').splitlines() or [''])[0].strip()
			except OSError:
				first = ''
			if first.lower().startswith('gitdir:'):
				raw_gd = Path(first[7:].strip())
				gd = (raw_gd if raw_gd.is_absolute() else (entry / raw_gd)).resolve()
				if gd.is_dir():
					r = {'name': entry.name, 'path': entry.resolve().as_posix(), 'branch': ActiveWorktreeLocator.__read_head_branch(gd)}
		return r
	# @used-by :func:`Df.Harness.lib.completion_compaction._build_compaction_index_payload()`
	# @used-by :func:`Df.Harness.lib.completion_recovery._build_dry_run_checkpoint()`
	# @used-by :func:`Df.Harness.lib.completion_recovery._execute_checkpoint_recovery()`
	# @used-by :func:`Df.Harness.lib.hook_pre_invocation_ops._format_active_worktrees_part()`
	# @used-by :meth:`Df.Harness.Gate.WorktreeIsolationGate.WorktreeIsolationGate.__active_worktrees_hint()`
	# @used-by :meth:`test_active_worktrees_diagnostics.ActiveWorktreesDiagnosticsTests.test_01_list_active_worktrees_parses_linked_worktrees_and_ignores_stale_or_non_worktree_dirs()`
	# @used-by :meth:`test_compaction_sha256_recovery.CompactionSha256RecoveryTests.test_04b_r1_file_uri_decoding_and_v1_active_worktrees()`
	@classmethod
	def list_active_worktrees(cls, root: Path, *, extra_roots: Sequence[Path | str]=()) -> list[dict[str, str]]:
		r, seen = ([], set())
		for raw in (root, *(extra_roots or ())):
			for wt_dir in cls.__find_worktrees_dirs(Path(raw).resolve()):
				for item in (cls.__read_worktree_entry(e) for e in sorted(wt_dir.iterdir(), key=lambda p: p.name.lower())):
					if None is not item and item['path'].lower() not in seen:
						seen.add(item['path'].lower())
						r.append(item)
		return r